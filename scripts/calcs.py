"""Optional local batch. Clean browser warms with demo only. No online fallback."""
import argparse
import hashlib
import base64
import json
import re
import zlib
from time import monotonic
from urllib.parse import urlsplit
from pathlib import Path
import xml.etree.ElementTree as ET
from variants import clean, load_player

ORIGIN = "https://app.solvedexile.com"

def public_asset(url):
    u = urlsplit(url)
    return (u.scheme == "https" and u.netloc == "app.solvedexile.com"
            and not u.query and not u.fragment
            and (u.path.startswith(("/_next/static/catalog/", "/_next/static/tree/"))
                 or "/telos-calcs." in u.path))

def isolate(ctx, assets, warmup, observe):
    ctx.remove_listener("response", observe)
    cached = {}
    for url, response in assets.items():
        if not public_asset(url):
            raise ValueError("非公开计算资源")
        try:
            body = response.body()
        except Exception:
            # This retry runs only before importing any local case.
            response = ctx.request.get(url, timeout=20000, max_redirects=0)
            if response.status != 200:
                raise ValueError("无法缓存公开计算资源")
            body = response.body()
        cached[url] = (response.headers.get("content-type","application/octet-stream"), body)

    def offline(route):
        req = route.request
        if req.method == "GET" and req.url in cached:
            mime, body = cached[req.url]
            route.fulfill(status=200, content_type=mime, body=body)
        else:
            route.abort()
    ctx.set_offline(True)
    ctx.route("**/*",offline)
    ctx.unroute("**/*",warmup)

def read_value(lines,key):
    rows=[s.strip() for s in lines.splitlines()
          if s.strip() and not re.match(r"^(▲|▼|\([+−-])",s.strip())]
    for label, value in zip(rows,rows[1:]):
        if label==key and re.fullmatch(r"\d[\d,]*(?:\.\d+)?",value):
            return float(value.replace(",",""))
    return None

def code(path, skill):
    root=clean(load_player(path))
    groups=root.findall("Skills/SkillSet/Skill")
    indexes=[i for i,g in enumerate(groups,1) if g.get("enabled")!="false" and len(g) and g[0].get("nameSpec")==skill]
    if len(indexes)!=1:
        raise ValueError("请选唯一且已启用的主技能英文名")
    root.find("Build").set("mainSocketGroup",str(indexes[0]))
    return base64.urlsafe_b64encode(zlib.compress(ET.tostring(root,encoding="utf-8"))).decode()

def batch(folder,skill,part,output):
    from playwright.sync_api import sync_playwright
    cases=json.loads((folder/"manifest.json").read_text(encoding="utf-8"))["cases"]
    if not 1<=len(cases)<=65 or output.exists():
        raise ValueError("使用新输出路径，每批最多 64 个变体和一个基准")
    demo=Path(__file__).resolve().parents[1]/"examples/mage.xml"
    if hashlib.sha256(demo.read_text(encoding="utf8").strip().encode()).hexdigest()!="4c5991a4d6f236bb1830daffb6d351c99ea8de0adb9a2c0712dbbbb47ef2045c":
        raise ValueError("预热样本已更改，拒绝联网")
    results=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome",headless=True,args=["--disable-http2","--disable-quic"])
        ctx=browser.new_context(locale="en-US",service_workers="block",viewport={"width":1600,"height":950})
        try:
            ctx.route_web_socket("**/*",lambda ws:ws.close())
            assets={}
            def warmup(route):
                req=route.request
                if req.method=="GET" and req.url.startswith(ORIGIN+"/"):
                    route.continue_()
                else:
                    route.abort()
            def observe(response):
                if response.status==200 and public_asset(response.url):
                    assets[response.url]=response
            ctx.route("**/*",warmup)
            ctx.on("response",observe)
            pg=ctx.new_page()
            pg.goto(ORIGIN+"/poe2",wait_until="commit",timeout=90000)
            def click(name,role="button"):
                pg.get_by_role(role,name=name,exact=True).first.click()
            calcs=pg.get_by_role("tabpanel",name="Calcs")
            box=pg.get_by_role("textbox",name="PoB import code")
            pick=calcs.get_by_role("combobox",name="Skill",exact=True).first
            def settle():
                pg.wait_for_timeout(1200)
                pg.get_by_role("status",name="Recalculating build").wait_for(state="hidden")
                pick.wait_for(timeout=16000)
            def submit(payload,offline=True):
                if not pg.url.startswith(ORIGIN+"/poe2") or (offline and pg.evaluate("navigator.onLine")):
                    raise RuntimeError("导入前离线状态或站点不符")
                box.fill(payload)
                click("Import as new build")
                pg.wait_for_timeout(750)
                discard=pg.get_by_role("button",name="Discard",exact=True)
                if discard.is_visible():
                    discard.click()
                pg.get_by_role("dialog",name="Builds").wait_for(state="hidden")
                click("Calcs","tab")
                settle()
            def panel_values():
                deadline=monotonic()+16
                while True:
                    lines=calcs.inner_text()
                    hit=read_value(lines,"Skill Average Hit")
                    if hit:
                        return hit,read_value(lines,"Mana Cost")
                    if monotonic()>=deadline:
                        raise ValueError("未读到法术平均击中，请检查技能和阶段。攻击或持续伤害请用 Bridge。")
                    pg.wait_for_timeout(180)
            pg.get_by_role("button",name="Paste a build code",exact=True).click(timeout=150000)
            submit(code(demo,"Frost Wall"),offline=False)
            panel_values()
            isolate(ctx,assets,warmup,observe)
            for row in cases:
                if pg.evaluate("navigator.onLine") or not pg.url.startswith("https://app.solvedexile.com/poe2"):
                    raise RuntimeError("离线状态或站点不符")
                if not re.fullmatch(r"[A-Za-z0-9_+-]+",row["id"]) or row["file"]!=row["id"]+".txt":
                    raise ValueError("候选编号无效")
                path=folder/row["file"]
                if path.resolve().parent!=folder.resolve():
                    raise ValueError("候选路径无效")
                pg.get_by_role("banner").first.get_by_role("button",name="Builds").first.click()
                click("Import")
                if not box.is_visible():
                    click("Code or link","tab")
                submit(code(path,skill))
                if pick.inner_text().strip().splitlines()[0].strip()!=skill:
                    raise ValueError("模拟器没有选中目标技能")
                if part:
                    group=calcs.get_by_role("radiogroup",name="Stat set: "+skill,exact=True)
                    radio=group.get_by_role("radio",name=part,exact=True)
                    radio.click()
                    settle()
                    if radio.get_attribute("aria-checked")!="true":
                        raise ValueError("无法核对技能阶段")
                hit,cost=panel_values()
                results.append(dict(id=row["id"],value=hit,verified=False,stats={},mana_cost=cost))
                print(row["id"],hit)
        finally:
            ctx.close()
            browser.close()
    output.write_text(json.dumps(dict(skill=skill,part=part,metric="Skill Average Hit",rows=results),indent=2),encoding="utf8")

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("folder",type=Path)
    a.add_argument("--skill",required=True)
    a.add_argument("--part",default="")
    a.add_argument("--out",type=Path,required=True)
    opt=a.parse_args()
    batch(opt.folder,opt.skill,opt.part,opt.out)
