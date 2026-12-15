#!/usr/bin/env python3
"""Pre-declared pilot gate (exit 0 = pass). Criteria fixed BEFORE seeing pilot labels:
 relabel share of accepted rows in [0.30,0.70]; final accept rate >= 0.80; mate share of rows <= 0.05;
 weighted MAE of final labels vs teacher-1M <= 20 cp AND below the 40k-only MAE; weighted MAE vs SF-1M not worse than 40k-only.
usage: n6_scale_gate.py qc.json out.json"""
import sys,json
q=json.loads(open(sys.argv[1]).read())
mate=q["reject_40k"].get("mate",0)/q["rows"]
c={"relabel_share_in_0.30_0.70":0.30<=q["relabel_share_of_accepted"]<=0.70,"final_accept_rate>=0.80":q["final_accept_rate"]>=0.80,
   "mate_share<=0.05":mate<=0.05,"MAE_vs_teacher1M<=20":q["weighted_MAE_vs_teacher1M"]["final_progressive"]<=20,
   "MAE_vs_teacher1M_below_40k_only":q["weighted_MAE_vs_teacher1M"]["final_progressive"]<q["weighted_MAE_vs_teacher1M"]["all_40k_only"],
   "MAE_vs_SF1M_not_worse":q["weighted_MAE_vs_SF1M"]["final_progressive"]<=q["weighted_MAE_vs_SF1M"]["all_40k_only"]}
r={"checks":c,"pass":all(c.values())};open(sys.argv[2],"w").write(json.dumps(r,indent=1));print(json.dumps(r,indent=1));sys.exit(0 if r["pass"] else 1)
