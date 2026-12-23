"""Interpreted Python subset: no exec/eval, imports, Python object access or I/O.

Policies select acquisitions from the public card. SDK observations are captured
by the broker, never returned as mutable objects to policy code. The sole output
is an opaque package token. Thus arbitrary policy-authored output is impossible.
"""
import ast
import copy
import hashlib
import time
from jockeybench.errors import Rejected
from jockeybench.research.adaptive.domains import SUPPORTED


class PolicyInvalid(Rejected): pass
class PolicyRuntimeError(RuntimeError): pass
TOKEN = object()
SDK_MARKER = object()

def source_hash(source): return hashlib.sha256(source.encode('utf-8')).hexdigest()

def parse_source(source):
    if not isinstance(source,str) or len(source.encode())>1024**2: raise PolicyInvalid('Invalid source size')
    try: tree=ast.parse(source)
    except (SyntaxError,RecursionError) as exc: raise PolicyInvalid('Invalid Python syntax') from exc
    if len(tree.body)!=1 or not isinstance(tree.body[0],ast.FunctionDef): raise PolicyInvalid('Exactly one function')
    f=tree.body[0];a=f.args
    if (f.name!='collect_evidence' or [x.arg for x in a.args]!=['sdk','context'] or a.posonlyargs
        or a.kwonlyargs or a.vararg or a.kwarg or a.defaults or f.decorator_list or f.returns
        or any(x.annotation for x in a.args)):
        raise PolicyInvalid('Required signature collect_evidence(sdk, context)')
    allowed=(ast.FunctionDef,ast.arguments,ast.arg,ast.Assign,ast.For,ast.If,ast.Return,
        ast.Expr,ast.Break,ast.Continue,ast.Pass,ast.Name,ast.Load,ast.Store,ast.Constant,
        ast.List,ast.Tuple,ast.Dict,ast.Subscript,ast.Call,ast.Attribute,ast.keyword,
        ast.Compare,ast.Eq,ast.NotEq,ast.Lt,ast.LtE,ast.Gt,ast.GtE,ast.In,ast.NotIn,
        ast.Is,ast.IsNot,ast.BoolOp,ast.And,ast.Or,ast.UnaryOp,ast.Not)
    for n in ast.walk(f):
        if not isinstance(n,allowed): raise PolicyInvalid('Unsupported syntax: '+type(n).__name__)
        if isinstance(n,ast.FunctionDef) and n is not f:raise PolicyInvalid('No helpers or recursion')
        if isinstance(n,ast.Name) and (n.id.startswith('_') or n.id in {'predict','winner','ranking','probabilities','results','submit'}):raise PolicyInvalid('Forbidden identifier')
        if isinstance(n,ast.Assign) and (len(n.targets)!=1 or not isinstance(n.targets[0],ast.Name) or n.targets[0].id in {'sdk','context'}):raise PolicyInvalid('Only local binding')
        if isinstance(n,ast.For) and (not isinstance(n.target,ast.Name) or n.target.id in {'sdk','context'}):raise PolicyInvalid('Only local loop target')
        if isinstance(n,ast.Attribute) and n.attr not in {'call','package','get'}:raise PolicyInvalid('Object access forbidden')
        if isinstance(n,ast.Call):
            if isinstance(n.func,ast.Name):
                if n.func.id not in {'len','range','sorted'} or n.keywords:raise PolicyInvalid('Unknown callable')
            elif isinstance(n.func,ast.Attribute):
                if n.func.attr in {'call','package'}:
                    if not isinstance(n.func.value,ast.Name) or n.func.value.id!='sdk':raise PolicyInvalid('SDK only')
                    if n.func.attr=='call':
                        if len(n.args)!=1 or not isinstance(n.args[0],ast.Constant) or n.args[0].value not in SUPPORTED:raise PolicyInvalid('Only four literal approved domains')
                        names=[k.arg for k in n.keywords]
                        if names != ([] if n.args[0].value=='track_context' else ['horse_number']):raise PolicyInvalid('Tool arguments')
                    elif n.args or n.keywords:raise PolicyInvalid('package has no arguments')
                elif n.keywords or not 1<=len(n.args)<=2:raise PolicyInvalid('dict.get signature')
            else:raise PolicyInvalid('No dynamic callables')
        if isinstance(n,ast.Return) and not (isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Attribute) and isinstance(n.value.func.value,ast.Name) and n.value.func.value.id=='sdk' and n.value.func.attr=='package'):
            raise PolicyInvalid('Return only the unmodified SDK package')
    return f

class Flow(Exception):
    def __init__(self,kind,value=None):self.kind,self.value=kind,value

def interpret(source,card,sdk,cpu_seconds=30):
    f=parse_source(source);env={'context':copy.deepcopy(card),'sdk':SDK_MARKER}
    started=time.process_time()
    def tick():
        if cpu_seconds is not None and time.process_time()-started>cpu_seconds:raise PolicyRuntimeError('Original strategy CPU limit')
    def bounded(value):
        # Original worker output ceiling, applied to policy-authored temporaries.
        # Evidence observations never enter this heap and are never truncated.
        pending=[(value,0)];size=0
        while pending:
            tick();v,depth=pending.pop()
            if depth>64:raise PolicyRuntimeError('Policy temporary nesting limit')
            if v is TOKEN or v is SDK_MARKER or isinstance(v,range):continue
            size+=32
            if isinstance(v,str):size+=len(v.encode())
            elif isinstance(v,(list,tuple)):pending.extend((x,depth+1) for x in v)
            elif isinstance(v,dict):pending.extend((x,depth+1) for kv in v.items() for x in kv)
            if size>1024**2:raise PolicyRuntimeError('Original worker output-sized temporary ceiling')
        return value
    def expr(n):
        tick()
        if isinstance(n,ast.Constant):return n.value
        if isinstance(n,ast.Name):return env[n.id]
        if isinstance(n,(ast.List,ast.Tuple)):return [expr(v) for v in n.elts]
        if isinstance(n,ast.Dict):return {expr(k):expr(v) for k,v in zip(n.keys,n.values)}
        if isinstance(n,ast.Subscript):return expr(n.value)[expr(n.slice)]
        if isinstance(n,ast.UnaryOp):return not expr(n.operand)
        if isinstance(n,ast.BoolOp):
            for v in n.values:
                x=expr(v)
                if isinstance(n.op,ast.And) and not x:return x
                if isinstance(n.op,ast.Or) and x:return x
            return x
        if isinstance(n,ast.Compare):
            a=expr(n.left)
            for op,bn in zip(n.ops,n.comparators):
                b=expr(bn)
                funcs={ast.Eq:lambda:a==b,ast.NotEq:lambda:a!=b,ast.Lt:lambda:a<b,ast.LtE:lambda:a<=b,ast.Gt:lambda:a>b,ast.GtE:lambda:a>=b,ast.In:lambda:a in b,ast.NotIn:lambda:a not in b,ast.Is:lambda:a is b,ast.IsNot:lambda:a is not b}
                if not funcs[type(op)]():return False
                a=b
            return True
        if isinstance(n,ast.Call):
            args=[expr(x) for x in n.args];kw={x.arg:expr(x.value) for x in n.keywords}
            if isinstance(n.func,ast.Name):
                if n.func.id=='range':return range(*args)
                if n.func.id=='len':return len(*args)
                # Never materialize an attacker-sized range; sorting card/list only.
                if len(args)!=1 or not isinstance(args[0],(list,tuple,dict)):raise PolicyInvalid('sorted requires existing finite container')
                return sorted(args[0])
            if n.func.attr=='get':
                value=expr(n.func.value)
                if not isinstance(value,dict):raise PolicyInvalid('get requires dict')
                return value.get(*args)
            if expr(n.func.value) is not SDK_MARKER:raise PolicyInvalid('SDK binding changed')
            if n.func.attr=='package':return TOKEN
            sdk.call(*args,**kw);return None
        raise PolicyInvalid('Unsupported expression')
    def block(nodes):
        for n in nodes:
            tick()
            if isinstance(n,ast.Assign):env[n.targets[0].id]=bounded(expr(n.value))
            elif isinstance(n,ast.Expr):expr(n.value)
            elif isinstance(n,ast.If):block(n.body if expr(n.test) else n.orelse)
            elif isinstance(n,ast.For):
                seq=expr(n.iter)
                if not isinstance(seq,(list,tuple,dict,range)):raise PolicyInvalid('Loop container')
                broken=False
                for value in seq:
                    tick();env[n.target.id]=value
                    try:block(n.body)
                    except Flow as e:
                        if e.kind=='break':broken=True;break
                        if e.kind!='continue':raise
                if not broken:block(n.orelse)
            elif isinstance(n,ast.Return):raise Flow('return',expr(n.value))
            elif isinstance(n,ast.Break):raise Flow('break')
            elif isinstance(n,ast.Continue):raise Flow('continue')
            elif not isinstance(n,ast.Pass):raise PolicyInvalid('Unsupported statement')
    try:block(f.body)
    except Flow as e:
        if e.kind=='return' and e.value is TOKEN:return sdk.package()
    raise PolicyInvalid('Missing package return')

def synthetic_cards():
    return [{'race_id':'synthetic-'+str(n),'day_index':0,'feature_asof':'2024-01-06T00:00:00+09:00',
             'facts':{'distance':1200 if n%2 else 1800,'surface':'turf' if n%2 else None,'direction':None,'venue':None},
             'runners':[{'number':str(i+1).zfill(2),'facts':{'draw':i+1,'sex':None,'carried_weight_tenths_kg':None},'announced_cancelled':False} for i in range(n)]} for n in (1,5,18)]
