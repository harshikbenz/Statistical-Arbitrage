import math


def kalman(b, p, q, r, a, x, y):
    prior=p+q
    error=y-a-x*b
    variance=x*x*prior+r
    gain=prior*x/variance
    return error/math.sqrt(variance), b+gain*error, (1-gain*x)**2*prior+gain**2*r, error, variance


def streak(previous,z):
    sign=1 if z>3 else -1 if z< -3 else 0
    return previous+sign if previous*sign>0 else sign


def signal(state,z,age,entry,exit_z,hold,paused=False):
    if paused:
        return 0,"pause"
    if state:
        if abs(z)>=4: return 0,"stop"
        if age>=hold: return 0,"timeout"
        if state*z>=-exit_z: return 0,"converged"
        return state,"hold"
    if entry<abs(z)<4: return (-1 if z>0 else 1),"entry"
    return 0,"flat"
