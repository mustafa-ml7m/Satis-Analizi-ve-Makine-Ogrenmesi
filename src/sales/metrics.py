import numpy as np


def metrics(actual, predicted):
    y, p = np.asarray(actual,float),np.asarray(predicted,float)
    y,p = y[y>0],p[y>0]
    if not len(y) or not np.isfinite(p).all():
        raise ValueError("Geçerli değerlendirme çifti yok.")
    errors = y-p
    pct = np.abs(errors)/y
    total = ((y-y.mean())**2).sum()
    return dict(mae=float(np.abs(errors).mean()),rmse=float(np.sqrt((errors**2).mean())),
                rmspe=float(np.sqrt((pct**2).mean())),mape=float(pct.mean()),
                wape=float(np.abs(errors).sum()/y.sum()),
                r2=float(1-(errors**2).sum()/total) if total else float(np.allclose(y,p)))


def quantiles(residuals):
    return tuple(map(float,np.quantile(np.concatenate(residuals),[0.1,0.9])))


def interval(log_pred, q):
    def inverse(value):
        return np.expm1(value).clip(min=0)
    return inverse(log_pred+min(q[0],0)),inverse(log_pred),inverse(log_pred+max(q[1],0))


def coverage(actual, lower, upper):
    return float(np.mean((actual>=lower)&(actual<=upper)))
