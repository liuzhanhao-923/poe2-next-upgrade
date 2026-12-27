"""Convert saved trade results locally. Only anonymous prices leave this process."""
import argparse, csv, json, hashlib, hmac, secrets
from pathlib import Path
from plan import instant,number

def convert(meta,folder):
    salt=secrets.token_bytes(32)
    for group in meta["groups"]:
        f=(folder/group["file"]).resolve()
        if not f.is_relative_to(folder.resolve()) or f.suffix.lower()!=".json":
            raise ValueError("仅支持报价目录内的 JSON")
        instant(group["observed"])
        res=json.loads(f.read_text(encoding="utf-8-sig"))
        rows=res.get("result",[]) if isinstance(res,dict) else res
        if not isinstance(rows,list) or not rows:
            raise ValueError("需要包含 listing 的完整在售条目")
        for r in rows:
            if not isinstance(r,dict) or not isinstance(r.get("listing"),dict):
                raise ValueError("请使用完整报价，不是搜索 ID")
            if r.get("item",{}).get("league",meta["league"])!=meta["league"]:
                continue
            listing=r["listing"]
            account=listing.get("account") or {}
            who=account.get("name") or account.get("id")
            price=listing.get("price") or {}
            if not who or price.get("currency") not in meta["units"] or price.get("type") not in ("~price","~b/o"):
                continue
            if listing.get("offers") or price.get("exchange") or price.get("item"):
                continue
            # One listing for one item. Reject bundles and ambiguous stack sizes.
            if r.get("item",{}).get("stackSize",1)!=1:
                continue
            key=hmac.new(salt,str(who).encode(),hashlib.sha256).hexdigest()[:20]
            yield [meta["league"],meta["market"],group["observed"],group["item"],key,
                   number(price["amount"],True),meta["units"][price["currency"]]]

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest",type=Path)
    ap.add_argument("--out",required=True,type=Path)
    a=ap.parse_args()
    rows=list(convert(json.loads(a.manifest.read_text(encoding="utf-8-sig")),a.manifest.parent))
    if not rows:
        raise ValueError("没有可用的单件明码报价")
    with a.out.open("x",encoding="utf-8",newline="") as f:
        w=csv.writer(f)
        w.writerow(["league","market","time","item","seller_key","price","unit"])
        w.writerows(rows)
    print(len(rows),"条单件报价，排序时再按卖家去重")
