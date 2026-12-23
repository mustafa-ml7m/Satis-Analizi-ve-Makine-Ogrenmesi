// Regression tests for Streamlit's real controls, layout and charts.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const url=process.env.TEST_UI || "http://127.0.0.1:8501";
const selected=process.argv.slice(2);
const include=key=>!selected.length || selected.includes(key);

async function test(){
  const browser=await chromium.launch(process.env.CHROMIUM_PATH ?
      {executablePath:process.env.CHROMIUM_PATH} : {channel:"msedge"});
  const p=await browser.newPage({viewport:{width:1440,height:1150},locale:"tr-TR"});
  p.setDefaultTimeout(25000);
  const charts=p.locator('[data-testid="stPlotlyChart"]');
  const ready=async()=>{
    await p.waitForTimeout(450);
    await p.locator('[data-testid="stSpinner"]').first().waitFor({state:"hidden"});
    await p.waitForTimeout(550);
    const errors=await p.locator('[data-testid="stException"]').allInnerTexts();
    assert.equal(errors.length,0,errors.join(" "));
  };
  const view=async(path,marker)=>{
    await p.goto(url+"/"+path);
    await p.getByText(marker,{exact:true}).first().waitFor();
    await ready();
  };
  const select=async(label,value)=>{
    const box=p.locator('[data-testid="stSelectbox"]').filter({hasText:label});
    await box.locator("input").click();
    const input=box.locator("input");
    await input.fill(value);
    await p.getByRole("option",{name:value,exact:true}).first().click();
    await ready();
  };
  const run=async(label,fn)=>{
    if(!include(label))return;
    try {await fn(); console.log("OK",label);}
    catch(e) {
      console.error("FAIL",label, e.message.slice(0,480));
      console.error((await p.locator("body").innerText()).slice(0,900));
      process.exitCode=1;
    }
  };
  try{
    await run("navigation",async()=>{
      await view("","Satış payı");
      const pages=[
        ["Magaza_Analizi","Gün profili"],
        ["Tahminler","CSV indir"],
        ["Model_Performansi","Eğitim geçmişi"],
        ["Senaryo_Analizi","Son 20 senaryo"],
        ["Veri_Yapisi","MySQL sorgu planları"],
        ["Sistem_Mimarisi","Tablo satır sayıları"],
        ["","Satış payı"]
      ];
      for(const [slug,marker] of pages){
        await p.locator('[data-testid="stSidebarNav"] a').filter({
          hasText:slug ? slug.split("_")[0].slice(0,2) : "Genel"
        }).and(p.locator('a[href$="/'+slug+'"]')).first().click();
        await p.getByText(marker,{exact:true}).first().waitFor();
        await ready();
        console.log("Sayfa",slug||"Genel_Bakis",await charts.count());
      }
    });
    await run("overview",async()=>{
      await view("","Satış payı");
      assert.equal(await charts.count(),4);
      const widths=[1440,1280,1024,768,390];
      for(const width of widths){
        await p.setViewportSize({width,height:1000});
        await p.waitForTimeout(450);
        const result=await p.locator(".k b").first().evaluate(b=>{
          const style=getComputedStyle(b);
          return [b.innerText,b.clientWidth,b.scrollWidth,b.offsetHeight,parseFloat(style.lineHeight)];
        });
        console.log("€",width,result);
        assert(result[0].includes("€") && result[2]<=result[1]+1 && result[3]<=result[4]+1);
      }
      await p.setViewportSize({width:1440,height:1150});
      await p.getByText("Mağaza başına",{exact:true}).click();
      await ready();
      assert.equal(await charts.count(),4);
      const line=charts.first();
      for(const period of ["1A","3A","6A","1Y","Tümü"]){
        await line.locator(".rangeselector .button").filter({hasText:period}).first().click();
      }
      await p.getByText("Toplam",{exact:true}).click();
      await ready();
    });
    await run("filters",async()=>{
      await p.setViewportSize({width:1440,height:1150});
      await view("","Satış payı");
      await select("Mağaza tipi","A");
      const shopCount=await p.locator(".k .note").first().innerText();
      assert(!shopCount.includes("1115"));
      await p.getByRole("button",{name:"Verileri yenile"}).click();
      await ready();
      assert.equal(await p.locator(".k .note").first().innerText(),shopCount);
      console.log("Tip A",shopCount);
      const date=p.locator('[data-testid="stDateInput"] input').first();
      await date.click();
      await p.locator('[role="gridcell"][aria-label*="January 2nd 2013"]').first().click();
      await p.locator('[role="gridcell"][aria-label*="January 31st 2013"]').first().click();
      await ready();
      assert((await date.inputValue()).includes("02.01.2013"));
      await p.getByText(/2013-01-02.*2013-01-31/).first().waitFor();
      console.log("Dönem",await date.inputValue());
    });
    await run("store",async()=>{
      await view("Magaza_Analizi","Gün profili");
      await select("Mağaza ara","Mağaza 2");
      await p.getByText(/Bu mağaza için ileri tarih planı yok/).first().waitFor();
      assert.equal(await charts.count(),3);
    });
    await run("performance",async()=>{
      await view("Model_Performansi","Eğitim geçmişi");
      await p.getByText("Tek mağaza incele",{exact:true}).click();
      await ready();
      await select("Mağaza ara","Mağaza 3");
      await p.getByText(/Mağaza 3 · HGB/).first().waitFor();
      assert.equal(await charts.count(),8);
    });
    await run("scenario",async()=>{
      await view("Senaryo_Analizi","Son 20 senaryo");
      await select("Mağaza ara","Mağaza 2");
      const slider=p.getByRole("slider");
      await slider.press("ArrowRight");
      await ready();
      for(const policy of ["Her açık gün promosyon var","Promosyon yok"]){
        await select("Promosyon politikası",policy);
        await p.getByRole("button",{name:"Tahmin Et"}).click();
        await p.getByText(/Veritabanına kaydedildi/).first().waitFor();
        await ready();
        await p.getByText(/Plan yok\./).first().waitFor();
        assert.equal(await charts.count(),1);
        console.log(policy,await p.locator(".k b").first().innerText());
      }
    });
    await run("partial",async()=>{
      await view("Senaryo_Analizi","Son 20 senaryo");
      const slider=p.getByRole("slider");
      for(let j=0;j<7;j++) await slider.press("ArrowLeft");
      await ready();
      const input=p.locator('[data-testid="stForm"] [data-testid="stDateInput"] input').first();
      await input.click();
      await input.press("Control+a");
      await input.pressSequentially("15092015");
      await input.press("Enter");
      await input.press("Escape");
      assert.equal(await input.inputValue(),"15.09.2015");
      assert.equal(await slider.getAttribute("aria-valuenow"),"7");
      await p.getByRole("button",{name:"Tahmin Et"}).click();
      await p.getByText(/Kısmi plan/).first().waitFor();
      await ready();
      console.log(await p.getByText(/Veritabanına kaydedildi/).first().innerText());
      assert.equal(await charts.count(),1);
    });
    await run("bench",async()=>{
      await view("Veri_Yapisi","MySQL sorgu planları");
      await p.getByText("Logaritmik eksen",{exact:true}).click();
      await ready();
      await p.getByText("MySQL sorgu planları",{exact:true}).click();
      await ready();
      assert.equal(await charts.count(),2);
      assert(await p.locator('[data-testid="stDataFrame"]').count()>=10);
    });
    await run("system",async()=>{
      await view("Sistem_Mimarisi","Tablo satır sayıları");
      const [api,db,active,loaded]=await p.locator(".k b").allInnerTexts();
      assert(api==="ok" && db==="ok" && active===loaded && Number(active)>0);
      assert(await p.locator('[data-testid="stImage"] img').first().evaluate(im=>im.naturalWidth>0));
    });
  }finally{
    await browser.close();
  }
}
test().catch(err=>{console.error(err);process.exitCode=1;});
