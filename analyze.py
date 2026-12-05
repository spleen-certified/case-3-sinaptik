"""Reproducible hypotheses on minimized source extracts; stdlib only."""
import sys,json,collections,statistics,datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common.utils import *
BASE=Path(__file__).resolve().parent
def main():
 data=BASE/'data';out=BASE/'results';out.mkdir(exist_ok=True)
 for m in json.loads((data/'manifest.json').read_text()):assert fingerprint(data/m['file'])==m['prepared_sha256'],m['file']
 orders=read(data/'orders.csv');subs=read(data/'subscribe.csv');transactions=read(data/'transactions.csv')
 ids={r['id'] for r in orders};assert len(ids)==len(orders)
 users=grouped(orders,'user_id');paid=[r for r in orders if r['status']=='paid' and r['trial']=='f' and float(r['amount'])>0]
 paidusers=grouped(paid,'user_id');trials=[r for r in orders if r['status']=='paid' and r['trial']=='t'];trialusers=grouped(trials,'user_id')
 cohort=[];deltas=[];direct=0;cut=max(dt(r['created_at']) for r in orders)
 for uid,rs in paidusers.items():
  first=min(dt(r['created_at']) for r in rs);before=[dt(r['created_at']) for r in trialusers.get(uid,[]) if dt(r['created_at'])<first]
  if before:
   days=(first-min(before)).total_seconds()/86400;deltas.append(days)
  else:days='';direct+=1
  cohort.append(dict(User=uid,FirstPaidOrderCreated=first.isoformat(),EarlierSuccessfulTrial=bool(before),DaysFromFirstTrial=days))
 write(out/'first_purchase_cohort.csv',list(cohort[0]),cohort)
 mature=[]
 for uid,rs in trialusers.items():
  first=min(dt(r['created_at']) for r in rs)
  prior=any(dt(r['created_at'])<first for r in paidusers.get(uid,[]))
  if not prior and first<=cut-datetime.timedelta(days=30):
   converted=any(first<=dt(r['created_at'])<=first+datetime.timedelta(days=30) for r in paidusers.get(uid,[]));mature.append((uid,converted))
 write(out/'trial_30d_cohort.csv',['User','Converted30d'],[dict(User=u,Converted30d=int(c)) for u,c in mature])
 providers={r['id']:r for r in read(data/'payment_providers.csv')};strata=collections.defaultdict(collections.Counter)
 for r in orders:strata[(r['provider_id'],r['created_at'][:7],r['trial'])][r['status']]+=1
 provrows=[]
 for (p,m,t),c in sorted(strata.items()):
  n=sum(c.values());provrows.append(dict(ProviderId=p,Provider=providers.get(p,{}).get('name','unknown'),Month=m,Trial=t,Orders=n,Paid=c['paid'],Failed=c['failed'],Other=n-c['paid']-c['failed'],PaidShare=c['paid']/n))
 write(out/'provider_month_trial.csv',list(provrows[0]),provrows)
 repeated=[dict(User=u,SuccessfulTrialOrders=len(rs),First=min(r['created_at'] for r in rs),Last=max(r['created_at'] for r in rs)) for u,rs in trialusers.items() if len(rs)>1]
 write(out/'repeated_trials.csv',['User','SuccessfulTrialOrders','First','Last'],repeated)
 periods=collections.Counter(r['period_id'] for r in paid)
 periodrows=[dict(PeriodId=k,Orders=n,Share=n/len(paid)) for k,n in periods.most_common()]
 write(out/'paid_periods.csv',list(periodrows[0]),periodrows)
 linked=collections.Counter(r['order_id'] for r in subs if r['order_id']);tx=grouped(transactions,'order_id')
 quality=dict(subscription_orders_missing=sum(r['order_id'] not in ids for r in subs if r['order_id']),transaction_orders_missing=sum(r['order_id'] not in ids for r in transactions),paid_orders_without_subscription=sum(not linked[r['id']] for r in paid),paid_orders_without_transaction=sum(r['id'] not in tx for r in paid),transaction_statuses=dict(collections.Counter(r['status'] for r in transactions)),duplicate_transaction_ids=len(transactions)-len({r['id'] for r in transactions}))
 summary=dict(orders=len(orders),users_with_orders=len(users),subscriptions=len(subs),transactions=len(transactions),order_statuses=dict(collections.Counter(r['status'] for r in orders)),first_order=min(r['created_at'] for r in orders),last_order=cut.isoformat(),paid_nontrial_orders=len(paid),paid_nontrial_users=len(paidusers),successful_trial_orders=len(trials),successful_trial_users=len(trialusers),buyers_without_earlier_observed_trial=direct,buyers_without_earlier_observed_trial_share=direct/len(paidusers),median_days_trial_to_purchase=statistics.median(deltas),trial_to_paid_under_3d=sum(x<3 for x in deltas),trial_to_paid_n=len(deltas),mature_30d_trial_users=len(mature),converted_30d=sum(x[1] for x in mature),repeated_trial_users=len(repeated),quality=quality)
 (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
