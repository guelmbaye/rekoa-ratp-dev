"""Offline validator for the deliberately small JSON Schema subset in schemas/.
Not a general JSON Schema implementation. Unknown keywords fail closed.
Contract validation is not operational authorization.
"""
from pathlib import Path
import json, re, hashlib, math
from datetime import datetime
SCHEMAS = Path(__file__).with_name("schemas")
class ContractError(ValueError): pass

def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()

def require(condition, message):
    if not condition: raise ContractError(message)

def read_json(path):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, f"duplicate key: {key}")
            out[key] = value
        return out
    def bad_constant(token): raise ContractError(f"non-finite JSON: {token}")
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=pairs, parse_constant=bad_constant)

def _validate(s, v, p):
    require(not (set(s) - {"$schema", "$ref", "anyOf", "enum", "type", "properties", "required", "additionalProperties", "items", "minLength", "pattern", "minimum", "format"}), p+": unsupported schema keyword")
    if "$ref" in s:
        require(re.fullmatch(r"[A-Za-z]+\.json", s["$ref"]) is not None, p+": unsafe reference")
        return _validate(read_json(SCHEMAS/s["$ref"]), v, p)
    if "anyOf" in s:
        for choice in s["anyOf"]:
            try: _validate(choice, v, p); return
            except ContractError: pass
        raise ContractError(p+": no allowed alternative")
    if "enum" in s: require(any(type(v) is type(x) and v == x for x in s["enum"]), p+": invalid enum")
    t=s.get("type")
    types={"string":lambda: type(v) is str,"integer":lambda: type(v) is int,"number":lambda: type(v) in (int,float) and (type(v) is int or math.isfinite(v)),"boolean":lambda: type(v) is bool,"array":lambda: type(v) is list,"object":lambda: type(v) is dict,"null":lambda: v is None}
    if t: require(t in types and types[t](), p+": invalid type")
    if t=="object":
        props=s["properties"]; require(set(s["required"])<=set(v),p+": missing field")
        require(set(v)<=set(props),p+": unexpected field")
        for k,x in v.items(): _validate(props[k],x,p+"."+k)
    if t=="array":
        for i,x in enumerate(v): _validate(s["items"],x,f"{p}[{i}]")
    if "minimum" in s: require(v>=s["minimum"],p+": below minimum")
    if "minLength" in s: require(len(v)>=s["minLength"] and bool(v.strip()),p+": empty string")
    if "pattern" in s: require(re.fullmatch(s["pattern"],v) is not None,p+": pattern mismatch")
    if s.get("format")=="date-time":
        require(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})",v) is not None,p+": timestamp with timezone required")
        try: datetime.fromisoformat(v.replace("Z","+00:00"))
        except ValueError as e: raise ContractError(p+": invalid timestamp") from e

def validate(name, value):
    require(re.fullmatch(r"[A-Za-z]+",name) is not None,"invalid schema name")
    _validate(read_json(SCHEMAS/(name+".json")),value,name)
    if name=="DiagnosticInput":
        obs=value["confirmed_observations"]
        require(all(e["assertion_type"] in {"CONFIRMED","OUTCOME_EVIDENCE"} and e["status"]=="ACTIVE" and e["context_ref"]==value["context"]["context_ref"] for e in obs),"unconfirmed, inactive or out-of-context evidence")
        require(len({e["evidence_id"] for e in obs})==len(obs),"duplicate evidence")
    if name=="Decision":
        i=value["issue"]; procedure=value["applicable_procedure_version"]; check=value["next_check_id"]
        require((i=="APPLICABLE")== (procedure is not None),"procedure/issue mismatch")
        require((i=="NEED_EVIDENCE")== (check is not None),"check/issue mismatch")
        if i=="APPLICABLE":
            guards=value["guard_results"]
            require({g["guard_id"] for g in guards}=={f"G0{n}" for n in range(1,7)} and len(guards)==6 and all(g["truth_state"]=="TRUE" for g in guards),"applicable decision lacks six true guards")
    if name=="ProcedureVersion":
        if value["valid_to"] is not None:
            require(datetime.fromisoformat(value["valid_to"].replace("Z","+00:00"))>datetime.fromisoformat(value["valid_from"].replace("Z","+00:00")),"invalid validity interval")
    if name=="DevelopmentCase": validate("DiagnosticInput",value["input"])
    return value
