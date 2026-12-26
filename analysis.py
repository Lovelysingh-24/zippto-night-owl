"""Experiment readout, habit check, scenarios, 4-week forecast. Run after run.py."""
import pandas as pd, numpy as np
from scipy import stats
o = pd.read_parquet('data/orders.parquet'); o['ts'] = pd.to_datetime(o.ts)
e = pd.read_csv('raw/experiment_assignment.csv').set_index('customer_id')
cu = pd.read_csv('raw/customers.csv', parse_dates=['signup_date']).set_index('customer_id').join(e)
L = pd.Timestamp('2026-09-28'); post = o[o.ts >= L]; pre = o[o.ts < L]
night, day = post[post.is_night], post[~post.is_night]
T = cu.experiment_group == 'free_delivery'
def per(s): return s.reindex(cu.index, fill_value=0)

print('## Randomisation')
print('SRM p =', stats.chisquare([T.sum(), (~T).sum()]).pvalue)
print('city p =', stats.chi2_contingency(pd.crosstab(cu.city, T)).pvalue)
bal = {'signup_day': (cu.signup_date - L).dt.days, 'pre_orders': per(pre.groupby('customer_id').size()),
       'pre_spend': per(pre.groupby('customer_id').gmv.sum())}
for k, v in bal.items():
    a, b = v[T], v[~T]
    print(k, round(a.mean(), 3), round(b.mean(), 3), 'p=%.3f' % stats.ttest_ind(a, b, equal_var=False).pvalue,
          'smd=%.4f' % ((a.mean()-b.mean())/v.std()))

post = post.assign(var=post.net_revenue-post.rider_cost-post.packaging)
night = post[post.is_night]
U = pd.DataFrame({'night_conversion': per(night.groupby('customer_id').size()).gt(0).astype(float),
    'night_orders': per(night.groupby('customer_id').size()), 'day_orders': per(post[~post.is_night].groupby('customer_id').size()),
    'all_orders': per(post.groupby('customer_id').size()), 'night_margin_pre_store': per(night.groupby('customer_id')['var'].sum()),
    'total_margin_pre_store': per(post.groupby('customer_id')['var'].sum())})
def row(name, a, b):
    d = a.mean()-b.mean(); se = np.sqrt(a.var()/len(a)+b.var()/len(b))
    r = a.mean()/b.mean(); sr = abs(r)*np.sqrt(a.var()/len(a)/a.mean()**2+b.var()/len(b)/b.mean()**2)
    print(f'{name}: free={a.mean():.4f} control={b.mean():.4f} diff={d:.4f} CI[{d-1.96*se:.4f},{d+1.96*se:.4f}] '
          f'lift={100*(r-1):.2f}% CI[{100*(r-1.96*sr-1):.2f},{100*(r+1.96*sr-1):.2f}] p={2*stats.norm.sf(abs(d/se)):.3g}')
print('## Effects per assigned user (8 weeks)')
for c in U: row(c, U[c][T], U[c][~T])
print('## Per order (user-clustered delta method)')
for label, col, df in [('night_aov','gmv',night),('all_aov','gmv',post),('night_margin_per_order_full','cm',night)]:
    g = df.groupby('customer_id').agg(y=(col,'sum'), n=(col,'size')).join(e)
    res = []
    for grp in ['free_delivery','control']:
        x = g[g.experiment_group == grp]; R = x.y.sum()/x.n.sum()
        res.append((R, (x.y-R*x.n).var()/len(x)/x.n.mean()**2))
    d = res[0][0]-res[1][0]; se = np.sqrt(res[0][1]+res[1][1])
    print(f'{label}: free={res[0][0]:.2f} control={res[1][0]:.2f} diff={d:.2f} CI[{d-1.96*se:.2f},{d+1.96*se:.2f}] p={2*stats.norm.sf(abs(d/se)):.3g}')

print('## Novelty: night orders per user by week')
wk = night.assign(w=(night.ts-L).dt.days//7+1)
m = wk.pivot_table(index='customer_id', columns='w', values='order_id', aggfunc='count').reindex(cu.index).fillna(0)
for w in m: row(f'week{w}', m[w][T], m[w][~T])
slope = m.values @ ((np.arange(8)-3.5)/42)  # per-user OLS slope over weeks
s = pd.Series(slope, index=m.index); t = stats.ttest_ind(s[T], s[~T], equal_var=False)
print('slope difference (orders/user/week):', s[T].mean()-s[~T].mean(), 'p =', t.pvalue)

print('## Habit: do night users order more by day? (descriptive difference-in-differences)')
ad = per(night.groupby('customer_id').size()).gt(0)
chg = per(day.groupby('customer_id').size())/8 - per(pre[~pre.is_night].groupby('customer_id').size())/8
a, b = chg[ad], chg[~ad]
print('adopters pre/post day orders per week', per(pre.groupby('customer_id').size())[ad].mean()/8, per(day.groupby('customer_id').size())[ad].mean()/8)
print('non-adopters', per(pre.groupby('customer_id').size())[~ad].mean()/8, per(day.groupby('customer_id').size())[~ad].mean()/8)
print('DiD', a.mean()-b.mean(), 'p =', stats.ttest_ind(a, b, equal_var=False).pvalue)

print('## Scenarios: night contribution over 8 weeks if everyone got one arm')
for city in ['ALL','Bengaluru','Mumbai','Gurugram','Hyderabad']:
    ids = cu.index if city == 'ALL' else cu.index[cu.city == city]
    n_st = 16 if city == 'ALL' else 4
    n2 = night[night.customer_id.isin(ids)]
    if city != 'ALL': n2 = night[night.city == city]; ids = cu.index[cu.city == city]
    out = []
    for grp in ['control','free_delivery']:
        x = n2[n2.grp == grp]; k = len(ids)/(cu.loc[ids].experiment_group == grp).sum()
        orders, var = len(x)*k, x['var'].sum()*k
        out.append(f"{grp}: orders/store-night={orders/(n_st*56):.1f} breakeven={2300/(var/orders):.1f} total={var-n_st*56*2300:,.0f}")
    print(city, ' | '.join(out))

print('## Forecast: night orders, next 28 nights (weekday factor x damped recent trend)')
s = night.groupby([night.ts.dt.normalize(), 'city']).size().unstack()
def fc(train, h):
    wk = train.resample('7D').sum(); level = wk.tail(3).mean()/7
    slope = np.polyfit(range(4), wk.tail(4), 1)[0]/7
    dow = train.groupby(train.index.dayofweek).mean()/train.mean()
    idx = pd.date_range(train.index[-1]+pd.Timedelta('1D'), periods=h)
    return pd.DataFrame({c: [(level[c]+slope[list(train.columns).index(c)]*sum(0.7**j for j in range(i//7+1)))*dow[c][d.dayofweek]
                             for i, d in enumerate(idx)] for c in train}, index=idx)
bt = fc(s.iloc[:-14], 14); act = s.iloc[-14:]
err = (bt.sum(axis=1)-act.sum(axis=1)); print('backtest (14 nights) daily MAPE %.1f%%, bias %.1f%%' % (100*(err.abs()/act.sum(axis=1)).mean(), 100*err.sum()/act.values.sum()))
f = fc(s, 28); f.round(1).to_csv('data/forecast.csv', index_label='date')
print(f.resample('7D').sum().round(0)); print('actual weekly'); print(s.resample('7D').sum())

print('## 2 night stores instead of 4 (control arm, assumes all demand is kept)')
for city in ['Gurugram','Hyderabad']:
    ids = cu.index[cu.city == city]; x = night[(night.city == city) & (night.grp == 'control')]
    var = x['var'].sum()*len(ids)/(cu.loc[ids].experiment_group == 'control').sum(); cost = 2*56*2300
    print(city, 'total=%.0f, demand needed to break even=%.0f%%' % (var-cost, 100*cost/var))
