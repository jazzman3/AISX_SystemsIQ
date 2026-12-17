"""Reproducible synthetic scientific benchmarks; never a physical safety controller."""
import hashlib
import numpy as np
import networkx as nx
from scipy.special import logsumexp
from scipy.stats import norm
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor, RandomForestClassifier, IsolationForest
from sklearn.linear_model import LinearRegression
from sklearn.svm import SVR
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, WhiteKernel
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split, KFold, cross_val_score
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error, f1_score, roc_auc_score
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.stats.diagnostic import acorr_ljungbox

def synthetic(seed=42,n=240):
    r=np.random.default_rng(seed); x=r.uniform(0,1,(n,3)); y=3*x[:,0]+2*np.sin(5*x[:,1])+x[:,2]**2+0.03*r.normal(size=n)
    return x,y

def viterbi(obs):
    """Fixed, documented Gaussian HMM; inference, not fitted parameters."""
    obs=np.asarray(obs,float); trans=np.log([[.96,.04],[.12,.88]])
    emissions=norm.logpdf(obs[:,None],loc=[0,3],scale=[1,1]); dp=np.log([.9,.1])+emissions[0]; back=[]
    for e in emissions[1:]:
        s=dp[:,None]+trans; back.append(s.argmax(axis=0)); dp=s.max(axis=0)+e
    states=[int(dp.argmax())]
    for b in reversed(back): states.append(int(b[states[-1]]))
    return states[::-1]

def benchmark(seed=42):
    x,y=synthetic(seed); a,b=train_test_split(np.arange(len(y)),test_size=.3,random_state=seed); c,d=train_test_split(b,test_size=.5,random_state=seed)
    models={'Linear':LinearRegression(),'Random forest':RandomForestRegressor(n_estimators=50,random_state=seed,n_jobs=1),'Gradient boost':GradientBoostingRegressor(random_state=seed),'SVR':make_pipeline(StandardScaler(),SVR(C=20,epsilon=.04)),'Gaussian process':GaussianProcessRegressor(kernel=RBF(1)+WhiteKernel(.001),optimizer=None,normalize_y=True)}
    scores={}
    for name,m in models.items():
        cv=-cross_val_score(m,x[a],y[a],cv=KFold(3,shuffle=True,random_state=seed),scoring='neg_root_mean_squared_error'); m.fit(x[a],y[a]); p=m.predict(x[d]); scores[name]={'cv_rmse':float(cv.mean()),'test_rmse':float(mean_squared_error(y[d],p)**.5),'test_r2':float(r2_score(y[d],p))}
    winner=min(scores,key=lambda k:scores[k]['cv_rmse']); m=models[winner]; residual=np.abs(y[c]-m.predict(x[c])); q=float(np.sort(residual)[min(len(c)-1,int(np.ceil((len(c)+1)*.9))-1)]); p=m.predict(x[d]); coverage=float(np.mean(abs(y[d]-p)<=q))
    r=np.random.default_rng(seed); t=np.arange(180); ext=(t>=90).astype(float); series=100+.15*t+8*np.sin(2*np.pi*t/12)+5*ext+r.normal(0,1,len(t)); cut=156
    forecasts={}; curves=[]
    for name,season,ex in [('ARIMA',(0,0,0,0),None),('SARIMA',(1,0,0,12),None),('SARIMAX',(1,0,0,12),ext)]:
        fit=SARIMAX(series[:cut],exog=None if ex is None else ex[:cut],order=(1,1,1),seasonal_order=season,enforce_stationarity=False,enforce_invertibility=False).fit(disp=False,maxiter=100)
        pred=fit.get_forecast(24,exog=None if ex is None else ex[cut:]); values=np.asarray(pred.predicted_mean); actual=series[cut:]; forecasts[name]={'rmse':float(mean_squared_error(actual,values)**.5),'mape':float(np.mean(abs((actual-values)/actual))*100),'ljung_box_p':float(acorr_ljungbox(fit.resid[24:],lags=[12],return_df=True)['lb_pvalue'].iloc[0]),'converged':bool(fit.mle_retvals['converged'])}
        if name=='SARIMAX': curves=[{'period':int(i),'actual':float(v),'forecast':float(f),'lower':float(ci[0]),'upper':float(ci[1])} for i,v,f,ci in zip(t[cut:],actual,values,pred.conf_int())]
    forecasts['Seasonal naive']={'rmse':float(mean_squared_error(series[cut:],np.tile(series[cut-12:cut],2))**.5),'mape':float(np.mean(abs((series[cut:]-np.tile(series[cut-12:cut],2))/series[cut:]))*100)}
    z=r.normal(size=(600,3)); labels=(z[:,0]+.7*z[:,1]+r.normal(0,.5,600)>1).astype(int); tr,te=train_test_split(np.arange(600),test_size=.25,random_state=seed,stratify=labels); clf=RandomForestClassifier(n_estimators=60,random_state=seed).fit(z[tr],labels[tr]); iso=IsolationForest(random_state=seed,contamination=.1).fit(z[tr]); obs=np.r_[r.normal(0,1,25),r.normal(3,1,25)]; states=viterbi(obs)
    return {'seed':seed,'synthetic':True,'surrogate':scores,'winner':winner,'interval_half_width':q,'interval_coverage':coverage,'validation_r2':float(r2_score(y[c],m.predict(x[c]))),'dataset_version':hashlib.sha256(x.astype('<f8').tobytes()+y.astype('<f8').tobytes()).hexdigest(),'forecast':forecasts,'forecast_curve':curves,'maintenance_auc':float(roc_auc_score(labels[te],clf.predict_proba(z[te])[:,1])),'maintenance_f1':float(f1_score(labels[te],clf.predict(z[te]))),'anomaly_flags':int(sum(iso.predict(z[te])==-1)),'hmm_accuracy':float(np.mean(np.array(states)==np.r_[np.zeros(25),np.ones(25)])),'model':m,'train_min':x[a].min(axis=0).tolist(),'train_max':x[a].max(axis=0).tolist()}

def topology(nodes,edges):
    g=nx.Graph(); g.add_nodes_from((n['id'],{'lat':n['lat'],'lon':n['lon']}) for n in nodes)
    for e in edges:
        if e[0] not in g or e[1] not in g: raise ValueError('Unknown node')
        a,b=[g.nodes[i] for i in e]; lat1,lat2=np.radians([a['lat'],b['lat']]); dl=np.radians(b['lon']-a['lon']); h=np.sin((lat2-lat1)/2)**2+np.cos(lat1)*np.cos(lat2)*np.sin(dl/2)**2; g.add_edge(*e,km=float(6371*2*np.arcsin(np.sqrt(np.clip(h,0,1)))))
    return {'components':nx.number_connected_components(g),'articulation_points':list(nx.articulation_points(g)),'edges':[{'source':a,'target':b,'km':d['km']} for a,b,d in g.edges(data=True)]}
