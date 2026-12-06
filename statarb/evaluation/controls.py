"""Evaluator-only planted regimes. This module never chooses a model or parameter."""
import numpy as np
from ..research.formation import formation
from ..strategy.signals import streak


def break_control(m):
    if m.meta.get("source")!="synthetic-v1": return []
    t=len(m.days)//2
    # Fit the designated pair on its own 252 observations immediately before the shock.
    # Preserve the OU mean and spread scale across the event to measure alarm delay.
    models,_=formation(m,t,forced=True)
    if not models: return [dict(control="planted break",status="undefined formation hedge")]
    model=models[0]
    rows=[]
    for label,begin,end in (("pre-break training control",t-252,t),("planted break",t,min(t+63,len(m.days)))):
        s=(m.close[begin:end,model.y]-model.a-model.b*m.close[begin:end,model.x]-model.mu)/np.sqrt(model.variance)
        count=0
        triggers=[]
        for j,z in enumerate(s):
            count=streak(count,z)
            if abs(count)==5: triggers.append(j+1)
        rows.append(dict(control=label,sessions=len(s),breach_episodes=len(triggers),
            first_alarm_sessions=triggers[0] if triggers else None,mean_abs_fixed_z=np.mean(abs(s))))
    return rows
