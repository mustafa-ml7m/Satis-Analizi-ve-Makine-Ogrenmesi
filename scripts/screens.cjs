// Headless acceptance tests against the running project, with real browser captures.
const { chromium } = require("playwright-core");
const { mkdirSync, readFileSync, existsSync } = require("node:fs");
const { resolve } = require("node:path");
const assert = require("node:assert/strict");

const api = process.env.TEST_API || "http://127.0.0.1:8000";
const ui = process.env.TEST_UI || "http://127.0.0.1:8501";
const output = "docs/screenshots";
const selected = new Set(process.argv.slice(2));
const include = name => !selected.size || selected.has(name);
const pages = [
  ["", "Satış payı", 4, 1550],
  ["Magaza_Analizi", "Promosyon ve satış dağılımı", 3, 1400],
  ["Tahminler", "CSV indir", 3, 1600],
  ["Model_Performansi", "Eğitim geçmişi", 8, 3320],
  ["Senaryo_Analizi", "Son 20 senaryo", 1, 1560],
  ["Veri_Yapisi", "MySQL sorgu planları", 2, 1680],
  ["Sistem_Mimarisi", "Tablo satır sayıları", 0, 1650],
];

async function capture(page, name) {
  const error = page.locator('[data-testid="stException"]');
  assert.equal(await error.count(), 0, await error.allTextContents().then(a=>a.join(" ")));
  await page.locator('[data-testid="stSpinner"]').first().waitFor({state:"hidden"});
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(650);
  await page.screenshot({path: output + "/" + name + ".png", animations:"disabled"});
  console.log("OK", name);
}

async function run() {
  mkdirSync(output, {recursive:true});
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ?
    {executablePath:process.env.CHROMIUM_PATH} : {channel:"msedge"});
  try {
    const page = await browser.newPage({locale:"tr-TR",viewport:{width:1660,height:1300}});
    page.setDefaultTimeout(40000);
    const get = async path => {
      const answer = await page.request.get(api+path);
      assert.equal(answer.status(),200,path);
      return answer.json();
    };
    const health = await get("/health");
    if (include("swagger")) {
      const spec = await get("/openapi.json");
      const total = Object.values(spec.paths).flatMap(x=>Object.keys(x)).length;
      assert.equal(total,18);
      if (process.env.CHROMIUM_PATH || existsSync("tmp/results/swagger-ui-bundle.js")) {
        const assets = process.env.CHROMIUM_PATH ? require("swagger-ui-dist").getAbsoluteFSPath()
          : resolve("tmp/results");
        for (const filename of ["swagger-ui.css","swagger-ui-bundle.js"]) {
          await page.route("https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/"+filename,
            route => route.fulfill({path:assets+"/"+filename}));
        }
      }
      await page.goto(api+"/docs");
      await page.locator(".opblock").nth(total-1).waitFor({timeout:25000});
      await page.setViewportSize({width:1480,height:1920});
      await capture(page,"swagger");
    }
    if (include("mysql")) {
      const data = JSON.parse(readFileSync(process.env.MEASUREMENTS || "tmp/results/measurements.json","utf8"));
      assert.equal(data.tables.length,20);
      const rows = data.tables.map(row => {
        const name = row["Tables_in_"+data.database.db];
        assert.match(name,/^[a-z_]+$/);
        const count = health.table_counts[name];
        return "<tr><td>"+name+"</td><td>"+row.Table_type+"</td><td>"+
          (count==null ? "—" : count.toLocaleString("tr-TR"))+"</td></tr>";
      }).join("");
      await page.goto("about:blank");
      await page.setViewportSize({width:1250,height:1160});
      await page.setContent(`<html lang="tr"><meta charset="utf-8"><style>
        body{background:#0b1220;color:#e2e8f0;font:19px system-ui;margin:48px 94px}
        header{color:#a5b4fc;font-weight:600;letter-spacing:2px}h1{font-size:32px;margin:16px 0}
        table{width:100%;border-collapse:collapse;background:#111d30}
        td,th{text-align:left;border-bottom:1px solid #253449;padding:8px 24px}
        td{font:18px/1.35 monospace}td:nth-child(2){color:#93c5fd}
        td:last-child,th:last-child{text-align:right}th{background:#253554}p{color:#9cacc4}
        </style><header>MYSQL ${data.database.version} &nbsp; / &nbsp; ${data.database.db}</header>
        <h1>SHOW FULL TABLES</h1><table><tr><th>Tablo veya görünüm</th><th>Tür</th>
        <th>Satır sayısı</th></tr>${rows}</table>
        <p>MySQL sorgu sonucu ve /health sayımları. Çizgi, sağlık sorgusuna dahil olmayan nesneleri gösterir.</p></html>`);
      await capture(page,"mysql");
    }
    for (let [i,[path,marker,n,height]] of pages.entries()) {
      const name = String(i+1).padStart(2,"0");
      if (!include(name)) continue;
      assert.equal(health.model_status,"ready");
      await page.setViewportSize({width:1660,height});
      await page.goto(ui+"/"+path);
      const failure=page.locator('[data-testid="stException"]').first();
      await page.getByText(marker,{exact:true}).first().or(failure).first().waitFor();
      if(await failure.isVisible()) throw Error(await failure.innerText());
      if (name==="05") {
        await page.getByRole("button",{name:"Tahmin Et",exact:true}).click();
        await page.getByText(/Veritabanına kaydedildi/).first().waitFor();
      }
      if (n) await page.locator('[data-testid="stPlotlyChart"]').nth(n-1).waitFor();
      if (["03","04","05","06","07"].includes(name)) {
        await page.locator('[data-testid="stDataFrame"]').first().waitFor();
      }
      await capture(page,name);
      if (name==="03") {
        await page.getByLabel("Mağaza numarasına göre filtrele").fill("11");
        await page.getByLabel("Mağaza numarasına göre filtrele").press("Enter");
        await page.waitForTimeout(1000);
        await page.locator('[data-testid="stSpinner"]').first().waitFor({state:"hidden"});
        const download = page.waitForEvent("download");
        await page.getByText("CSV indir",{exact:true}).click();
        const csv = await download;
        assert.equal(csv.suggestedFilename(),"tahminler.csv");
        const rows=readFileSync(await csv.path(),"utf8").trim().split(/\r?\n/).slice(1);
        assert(rows.length && rows.every(row=>row.split(",")[0].includes("11")));
        console.log("OK CSV",rows.length);
      }
    }
  } finally {
    await browser.close();
  }
}
run().catch(err=>{console.error(err);process.exitCode=1;});
