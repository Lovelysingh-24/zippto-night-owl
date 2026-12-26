import duckdb, pathlib, re
from reportlab.platypus import *
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
db = duckdb.connect(); db.execute(pathlib.Path('sql/01_clean.sql').read_text())
S = getSampleStyleSheet(); S['BodyText'].fontSize=9.5; S['BodyText'].leading=12.5; S['Code'].fontSize=7; S['Code'].leading=8.5
story=[]
H=lambda t: story.append(Paragraph(t,S['Heading2']))
P=lambda *t: story.extend(Paragraph(x,S['BodyText']) for x in t)
def T(rows):
    t=Table([[Paragraph(str(c),S['BodyText']) for c in r] for r in rows],hAlign='LEFT')
    t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.grey),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8eaf0')),('VALIGN',(0,0),(-1,-1),'TOP')]))
    story.extend([t,Spacer(1,6)])
def Q(sql):
    df=db.execute(sql).df().round(2); T([list(df.columns)]+df.astype(object).values.tolist())

story.append(Paragraph('CFO memo: Zippto night delivery',S['Title']))
P('<b>Decision.</b> Do not keep nights as they run today. (1) End free night delivery now and charge Rs 25. (2) Keep night in Bengaluru. Keep Mumbai, which is at about break-even. (3) In Gurugram and Hyderabad, trial 2 night stores instead of 4 for 4 weeks; close night there if the city still loses money.')
H('Evidence')
P('<b>1. Nights lose money today.</b> Contribution is Rs -21.5 per night order against Rs +97.2 by day, a loss of Rs 6.3 lakh in 8 weeks (about Rs 41 lakh a year at this rate). Before the store cost a night order earns about Rs 48.7; the store cost is Rs 70.2 per order.',
  '<b>2. Free delivery buys little and the effect fades.</b> Night orders per user rose 14.9% (95% CI 10.0 to 19.7), but night conversion did not move (+1.7%, p=0.38) and margin per night order fell Rs 24.5. Total margin per user fell 2.0% (CI -3.7 to -0.3). The order lift went from 37% in week 1 to 0% in week 8.',
  '<b>3. Density decides.</b> At the Rs 25 fee a store needs about 37 orders a night to break even. Bengaluru does 43, Mumbai 37, Gurugram and Hyderabad about 21. There is no sign that night builds a daytime habit: free delivery produced no detectable rise in day orders (+1.0%, CI -0.8 to 2.7).')
H('What it is worth (8 weeks, night contribution)')
T([['Scenario','Rs'],['As run (half of users free)','-6.3 lakh'],['Everyone pays Rs 25, same stores','-3.7 lakh'],['Plus 2 stores in Gurugram and Hyderabad, if all demand is kept','about +1.4 lakh']])
H('Risks')
P('The last line is a ceiling. With 2 stores, Gurugram must keep about 89% of orders and Hyderabad about 85% to break even, and wider delivery areas may hurt delivery times and rider cost.',
  'Scenarios extrapolate one experiment arm to all users. Week 8 alone still allows a lift of up to about 7%. Refunds are excluded from margin (cost sheet definition); counting their full value makes night Rs -34.4 per order.',
  'Eight weeks cannot show long-term retention or what closing nights would do to daytime loyalty.')
story.append(PageBreak())

H('Data quality (M1)')
T([['Issue','Rows affected','Fix'],
 ['Duplicate order_id rows (1,547 pairs across two source systems, 2,155 within one)','3,702 removed','Keep one per order_id; values agree once time and city are standardised'],
 ['City spellings, 13 variants','102,359 non-standard (20,665 with stray spaces)','Trim, lower-case, map to 4 cities'],
 ['UTC timestamps (legacy_pos, ending Z)','102,224','Add 5h30m before any night/day split'],
 ['Test orders (C_TEST_QA, Rs 1)','917 raw, 900 after de-duplication','Removed'],
 ['Refunds stored as negative rows','10,005','Summed per original order_id; dated by the original order, since refund rows are stamped 6 hours later'],
 ['Cancelled orders','8,661','Excluded from delivered metrics']])
T([['Step','Rows'],['Raw','340,249'],['After de-duplication','336,547'],['After removing test orders','335,647'],['Delivered orders (refund and cancelled rows set aside)','316,981']])
H('Unit economics since launch (M2)')
P('Net revenue = 22% of (GMV - discount) + delivery fee. Contribution = net revenue - rider (by hour) - Rs 7 packaging - night store cost. Store cost = Rs 2,300 x 16 night stores x 56 nights, allocated to night orders by city and week. <b>Night orders are not margin-positive in any city.</b>')
B="CASE WHEN hr<4 THEN '00-04' WHEN hr<6 THEN '04-06' WHEN hr<12 THEN '06-12' WHEN hr<18 THEN '12-18' WHEN hr<22 THEN '18-22' ELSE '22-24' END"
M="count(*) AS orders, avg(gmv) AS gmv, avg(net_revenue) AS net_rev, avg(rider_cost) AS rider, avg(packaging) AS pack, avg(store_cost) AS store, avg(cm) AS margin"
Q(f"SELECT {B} AS band, {M} FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1")
Q(f"SELECT city, CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, {M} FROM orders WHERE since_launch GROUP BY 1,2 ORDER BY 1,2")

P('Margin per order (Rs) by hour band and city:')
hb=db.execute(f"SELECT {B} AS band, city, avg(cm) AS m FROM orders WHERE since_launch GROUP BY 1,2").df().pivot(index='band',columns='city',values='m').round(1).reset_index()
T([list(hb.columns)]+hb.astype(object).values.tolist())
H('Experiment readout (M4)')
P('<b>Randomisation.</b> 21,098 free and 20,902 control (sample ratio p=0.34). City (p=0.49), pre-launch orders (p=0.83) and spend (p=0.53) are balanced. Signup date differs by 3 days (p=0.009, standardised difference 0.026): statistically detectable, too small to matter.',
  '<b>Method.</b> All assigned users, 28 Sep to 22 Nov. Welch 95% intervals per user; delta method, clustered by user, for per-order ratios. Per-user margin excludes the fixed store cost. Several metrics are tested without multiplicity correction, so treat p values near 0.05 with care.')
T([['Metric','Free','Control','Difference (95% CI)','p'],
 ['Night conversion','21.53%','21.18%','+0.35 pts (-0.43 to 1.14)','0.38'],
 ['Night orders per user','0.747','0.650','+0.097 (0.067 to 0.126)','&lt;0.001'],
 ['All orders per user','4.20','4.07','+0.129 (0.064 to 0.195)','&lt;0.001'],
 ['Night AOV (Rs)','475.5','474.5','+1.0 (-4.2 to 6.2)','0.71'],
 ['Margin per night order (Rs)','-32.9','-8.4','-24.5 (-26.0 to -22.9)','&lt;0.001'],
 ['Total margin per user (Rs)','364.4','371.8','-7.5 (-13.8 to -1.2)','0.02']])
P('<b>Novelty.</b> Weekly night-order lift, %: 36.6, 27.2, 12.1, 14.4, 10.2, 12.5, 7.5, 0.0. The downward slope is significant (p&lt;0.001). The 8-week average overstates the lasting effect.')
H('Bonus')
P('<b>Do night users order more by day?</b> Users who ordered at night went from 0.432 to 0.430 day orders a week; others went from 0.425 to 0.430. Difference-in-differences -0.007 (p=0.09). Users choose to order at night, so this is descriptive, not causal.',
  '<b>4-week night forecast</b> (weekday pattern x damped 4-week trend): about 3,570 orders a week (Bengaluru 1,190, Mumbai 1,140, Gurugram 640, Hyderabad 590). On a 14-night holdout, daily error was 3.2%. It assumes current pricing and stores, and no holiday effects.')
P('<b>Ask the data.</b> The dashboard has a keyword-based question box (no AI model). It answers about one measure at a time and refuses words it does not know.')
H('AI judgment (M7)')
P('<b>Where AI helped.</b> Claude (an AI model) profiled the data, wrote the SQL, the statistics, the dashboard and the first draft of this report.',
  '<b>Checks run.</b> Duplicate groups were compared field by field after standardising; row counts reconcile at each step; refunds were matched to originals (no orphans, none above order value).',
  '<b>Where AI was wrong.</b> After looking at a few sample pairs, it said duplicates were the same orders recorded by two source systems. Counting showed only 1,547 of 3,702 cross systems. Its first timestamp parser also assumed one format and crashed on the mixed data.')
H('Answer table (M3)')
for block in re.split(r'(?m)^-- (?=Q\d)', pathlib.Path('sql/02_questions.sql').read_text())[1:]:
    q,sql=block.split('\n',1); story.append(Paragraph(q,S['Heading3'])); Q(sql); story.append(Preformatted(sql.strip(),S['Code'],maxLineLength=110))
P('Queries run on the tables built by sql/01_clean.sql.')
SimpleDocTemplate('report.pdf',pagesize=A4,leftMargin=42,rightMargin=42,topMargin=36,bottomMargin=36).build(story)
