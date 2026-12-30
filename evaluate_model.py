"""Evaluate the original denial-risk model on independently generated synthetic cases."""
import json,random
from pathlib import Path
from sklearn.metrics import roc_auc_score,average_precision_score,brier_score_loss,confusion_matrix
from app import model
r=random.Random(123456)
X=[];y=[]
for _ in range(2000):
    f=[r.randrange(2) for _ in range(3)]
    X.append(f)
    y.append(int(r.random()<min(.95,.04+.35*(1-f[0])+.30*(1-f[1])+.25*(1-f[2]))))
p=model.predict_proba(X)[:,1]
report={'scope':'Synthetic generator only; not clinical or payer validation','sample_size':len(y),'positive_rate':sum(y)/len(y),
        'roc_auc':float(roc_auc_score(y,p)),'average_precision':float(average_precision_score(y,p)),
        'brier_score':float(brier_score_loss(y,p)),'threshold':0.5,
        'confusion_matrix':confusion_matrix(y,p>=.5,labels=[0,1]).tolist(),
        'feature_names':['eligibility','authorization','coding']}
print(json.dumps(report,indent=2))
Path('docs').mkdir(exist_ok=True)
Path('docs/synthetic_model_evaluation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
