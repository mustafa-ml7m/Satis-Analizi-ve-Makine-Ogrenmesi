from itertools import product

import numpy as np

NAIVE, RIDGE, HGB = "seasonal_naive", "ridge", "hist_gradient_boosting"
CANDIDATES = [(NAIVE,{}), *((RIDGE,dict(alpha=x)) for x in (0.1,1,10)),
              *((HGB,dict(max_iter=400,learning_rate=lr,max_leaf_nodes=n,l2_regularization=1.,
                          early_stopping=False,random_state=42))
                for lr,n in product((0.05,0.1),(31,63)))]


def select(scores):
    if any(len(s)!=3 for s in scores.values()) or len(scores)!=len(CANDIDATES):
        raise ValueError("Doğrulama tamamlanmadı.")
    def key(i):
        return float(np.mean(scores[i])),float(np.std(scores[i])),i
    best = [min((i for i,(a,_) in enumerate(CANDIDATES) if a==name),key=key)
            for name in (NAIVE,RIDGE,HGB)]
    return best, min(best,key=key)
