"""Regenerate the CI article figures from GitHub Actions timestamps and v0.0.2 policy."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, fontManager
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.ticker import MultipleLocator

root=Path(__file__).resolve().parent.parent
d=json.loads((root/"evidence/ci-chart-data.json").read_text())
out=root/"ci-figures"; out.mkdir(exist_ok=True)
font=Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
if font.exists():
    fontManager.addfont(str(font))
    plt.rcParams["font.family"]=FontProperties(fname=font).get_name()
else:
    plt.rcParams["font.family"]=["Noto Sans CJK SC","Microsoft YaHei","SimHei","DejaVu Sans"]
plt.rcParams.update({"font.size":11,"axes.unicode_minus":False,"axes.labelcolor":"#334155",
 "xtick.color":"#475569","ytick.color":"#475569","axes.edgecolor":"#CBD5E1",
 "figure.facecolor":"white","axes.facecolor":"white","text.color":"#172B4D","savefig.facecolor":"white","legend.frameon":False})
NAVY="#334E68"; TEAL="#168C8C"; BLUE="#5276BA"; GOLD="#D97732"; GRAY="#94A3B8"; LIGHT="#F1F5F9"
def style(ax,axis="x"):
    ax.spines[["top","right","left"]].set_visible(False)
    ax.set_axisbelow(True); ax.grid(axis=axis,color="#E2E8F0",linewidth=.8)
    ax.tick_params(axis="y",length=0)
def header(fig,title,subtitle,source):
    fig.text(.045,.965,title,fontsize=18,weight="bold",va="top")
    fig.text(.045,.91,subtitle,fontsize=10.5,color="#475569",va="top")
    fig.text(.045,.022,source,fontsize=9,color="#475569",va="bottom")
def save(fig,name):
    fig.savefig(out/name,dpi=180,bbox_inches="tight",pad_inches=.20);plt.close(fig)
def fmt(seconds):
    m,s=divmod(int(seconds),60)
    return f"{m}m {s:02d}s" if m else f"{s}s"
def getjob(jobs,name):
    return next(x for x in jobs if x["name"]==name)
def box(ax,x,y,w,h,label,fc=LIGHT,ec="#CBD5E1",fontsize=11,weight="normal"):
    r=FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.008,rounding_size=0.012",transform=ax.transAxes,
        fc=fc,ec=ec,lw=1.2);ax.add_patch(r)
    ax.text(x+w/2,y+h/2,label,ha="center",va="center",transform=ax.transAxes,
        fontsize=fontsize,weight=weight,linespacing=1.4)
    return r
def arrow(ax,p,q):
    ax.annotate("",xy=q,xytext=p,xycoords="axes fraction",textcoords="axes fraction",
        arrowprops=dict(arrowstyle="-|>",linewidth=1.4,color="#64748B",shrinkA=1,shrinkB=1))

# Figure 1: job duration, native fixture contribution, not additive.
old=d["jobs_580"]
names=["verify (windows-2025)","verify (ubuntu-24.04)","consumers","import","plan","CI Gate"]
labels=["Windows verify","Ubuntu verify","consumers","import","plan","CI Gate"]
dur=np.array([getjob(old,n)["elapsed_s"] for n in names])
fixture=np.array([next((s["elapsed_s"] or 0 for s in getjob(old,n).get("steps",[]) if s["name"]=="External browser driver against current native build"),0) for n in names])
fig,ax=plt.subplots(figsize=(10.8,5.4));fig.subplots_adjust(left=.20,right=.93,top=.76,bottom=.17)
header(fig,"优化前 #580：长时间等待集中在哪里？","成功全量 CI；计时来自每个 Job 的开始与结束时间","来源：Main CI #580；Job 并行执行，不能将所有条形相加作为工作流耗时。")
y=np.arange(len(names));ax.barh(y,fixture/60,color=GOLD,label="原生浏览器八个用例",height=.61)
ax.barh(y,(dur-fixture)/60,left=fixture/60,color=NAVY,label="其余 Job 时间",height=.61)
for i,(tot,f) in enumerate(zip(dur,fixture)):
    ax.text(tot/60+1.1,i,fmt(tot),va="center",fontsize=10,weight="bold")
    if f:
        ax.text(f/120,i,fmt(f),ha="center",va="center",color="white",weight="bold",fontsize=10)
ax.set_yticks(y,labels);ax.invert_yaxis();ax.set_xlim(0,108);ax.set_xlabel("Job 执行耗时（分钟）")
ax.legend(loc="upper center",bbox_to_anchor=(.5,1.13),ncol=2)
style(ax);save(fig,"01-baseline-job-cost.png")

# Figure 2: actual auto routing schematic; classify positive known paths first.
fig,ax=plt.subplots(figsize=(11,7.4));fig.subplots_adjust(left=.045,right=.955,top=.85,bottom=.10);ax.axis("off")
header(fig,"自动 CI：先识别变更，再选择验证范围","v0.0.2 的 auto 路由简图；非完整 flags 清单","来源：tools/ci/detect-changes.py、.github/workflows/ci.yml；混合已知路径取并集。")
box(ax,.02,.85,.25,.11,"PR：merge-base → HEAD\nmain：before → SHA",fontsize=11,weight="bold")
box(ax,.37,.85,.25,.11,"获取完整 Git diff\n不隐藏重命名的旧路径",fontsize=11,weight="bold")
box(ax,.72,.85,.26,.11,"按明确路径分类\n已知组取并集",fontsize=11,weight="bold")
arrow(ax,(.27,.905),(.37,.905));arrow(ax,(.62,.905),(.72,.905))
ax.text(.03,.79,"变更范围",fontsize=11,weight="bold",transform=ax.transAxes)
ax.text(.42,.79,"自动选中的重点检查",fontsize=11,weight="bold",transform=ax.transAxes)
rows=[
 ("文档、明确列出的截图","策略和编码检查、CI Gate；不跑业务测试", "#E2F3EF"),
 ("已知 UI / 展示路径","双平台 UI 构建、嵌入程序、真实 Chrome", "#E2F3EF"),
 ("外部浏览器驱动","双平台 driver 检查；标准用例 + U02", "#E6EEF8"),
 ("metrics / Grafana / deploy","分别选择 Go / Dashboard / 部署相关检查", "#E6EEF8"),
 ("后端、未知路径、diff 不可用","广泛日常正确性；风险变更另需扩展证据", "#FFF1E4"),
]
for i,(l,r,c) in enumerate(rows):
    y=.66-i*.126
    box(ax,.025,y,.32,.09,l,fc=c,fontsize=11)
    arrow(ax,(.35,y+.045),(.405,y+.045))
    box(ax,.41,y,.565,.09,r,fc=c,fontsize=11)
box(ax,.025,.015,.95,.085,"所有自动路由仍需执行策略检查与门禁；长时间测量不会由普通提交自动触发。",fc="#F1F5F9",fontsize=11,weight="bold")
save(fig,"02-auto-ci-routing.png")

# Figure 3: profile chart, explicit semantics as of v0.0.2.
fig,ax=plt.subplots(figsize=(11.5,5.8));fig.subplots_adjust(left=.04,right=.96,top=.79,bottom=.13);ax.axis("off")
header(fig,"分层验证：范围扩大，触发方式也发生变化","示例以广泛日常路由为基础；UI、文档等已知路径会选择更少相关检查","来源：CI-004 任务文档和 v0.0.2 的 run-browser-fixture.sh、ci.yml。")
headers=["验证范围","核心 Go / UI /\n驱动基础检查","U02\n短时导出","standard /\nlarge fixture /\nlarge schedule","Race、Phase 05、\nconsumer/import","长测量用例 +\nGo 性能诊断"]
widths=[.19,.161,.125,.174,.183,.167]
xs=np.cumsum([0]+widths)
for i,h in enumerate(headers):
    ax.add_patch(Rectangle((xs[i],.76),widths[i]-.004,.23,fc="#E8EEF7",ec="white",transform=ax.transAxes))
    ax.text(xs[i]+widths[i]/2,.875,h,ha="center",va="center",fontsize=10.5,weight="bold",transform=ax.transAxes)
matrix=[("auto\n广泛日常",["执行","执行","driver 变更\n仅 standard","另行要求","不执行"]),
 ("regression\n显式扩展回归",["执行","执行","三项均执行","执行","不执行"]),
 ("full\n显式手动完整",["执行","执行","三项均执行","执行","执行"])]
colors={"执行":"#D9F2EC","三项均执行":"#D9F2EC","driver 变更\n仅 standard":"#FFF0D9","另行要求":"#FFF0D9","不执行":"#F1F5F9"}
for i,(label,cells) in enumerate(matrix):
    y=.55-i*.21
    ax.add_patch(Rectangle((0,y),widths[0]-.004,.19,fc="#E8EEF7",ec="white",transform=ax.transAxes))
    ax.text(widths[0]/2,y+.095,label,ha="center",va="center",weight="bold",transform=ax.transAxes)
    for j,t in enumerate(cells,1):
        ax.add_patch(Rectangle((xs[j],y),widths[j]-.004,.19,fc=colors[t],ec="white",transform=ax.transAxes))
        ax.text(xs[j]+widths[j]/2,y+.095,t,ha="center",va="center",fontsize=10.5,transform=ax.transAxes)
ax.text(.01,.045,"高风险语义变更不能仅凭日常绿灯验收；正式 Tag 无合格历史证据时执行 regression，不隐式开启长测量。",transform=ax.transAxes,fontsize=10.4,color="#475569")
save(fig,"03-layered-validation.png")

# Figure 4: raw actual timestamps of #596, not idealized flow.
j=d["jobs_596"]
names=["plan","verify (windows-2025)","go-check (windows-2025)","driver-check (windows-2025)","verify (ubuntu-24.04)","go-check (ubuntu-24.04)","driver-check (ubuntu-24.04)","CI Gate"]
labels=["plan","Windows verify","Windows go-check","Windows driver-check","Ubuntu verify","Ubuntu go-check","Ubuntu driver-check","CI Gate"]
fig,ax=plt.subplots(figsize=(10.7,6.3));fig.subplots_adjust(top=.83,bottom=.13,left=.25,right=.94)
header(fig,"最终并行化 #596：实际执行时间线","六个双平台工作任务共享 plan，全部完成后 CI Gate 验证；工作流总耗时 5m00s","来源：Main CI #596 的 started_at / completed_at；consumers 和 import 按计划跳过。")
for i,n in enumerate(names):
    t=getjob(j,n); col=BLUE if "windows" in n else TEAL if "ubuntu" in n else NAVY
    ax.barh(i,t["elapsed_s"],left=t["offset_s"],height=.58,color=col,zorder=3)
    if t["elapsed_s"]>60:
        ax.text(t["offset_s"]+t["elapsed_s"]/2,i,fmt(t["elapsed_s"]),ha="center",va="center",color="white",weight="bold",fontsize=10)
    elif n=="CI Gate":
        ax.annotate(fmt(t["elapsed_s"]),(t["offset_s"]+t["elapsed_s"]/2,i),xytext=(t["offset_s"]-12,i),ha="right",va="center",fontsize=10)
    else:
        ax.text(t["offset_s"]+t["elapsed_s"]+4,i,fmt(t["elapsed_s"]),va="center",fontsize=10)
ax.set_yticks(range(len(names)),labels);ax.invert_yaxis();ax.set_xlim(0,305);ax.set_xticks(range(0,301,60),[f"{i//60}m" for i in range(0,301,60)])
ax.set_xlabel("自工作流开始的时间（分钟）");style(ax)
save(fig,"04-parallel-job-timeline.png")

# Figure 5: elapsed workflow timings; separate chart axes for migration and route examples.
runs={str(x["number"]):x for x in d["runs"] if x["name"]!="Docker Hub publication"}
rel=next(x for x in d["runs"] if x["id"]==52074676212)
fig,(ax,ap)=plt.subplots(1,2,figsize=(12.6,6.8),gridspec_kw={"width_ratios":[1.15,1]})
fig.subplots_adjust(left=.17,right=.96,top=.81,bottom=.15,wspace=.70)
header(fig,"真实 Actions 耗时：迁移进程与不同路由","各次运行验证范围、提交及 runner 条件不同；不能计算同等工作量的加速比例","来源：各 run 的 run_started_at 至 updated_at；#580 的执行关键路径另为 95m30s。")
labels=["#580 全量","#591 旧全量","#592 回归分离","#594 日常分层","#595 并行 PR","#596 并行 main"]
vals=[runs[n]["elapsed_s"] for n in ["580","591","592","594","595","596"]]
y=np.arange(len(vals))
ax.barh(y,np.array(vals)/60,color=[GRAY,GRAY,NAVY,BLUE,TEAL,TEAL],height=.55,zorder=3)
ax.set_yticks(y,labels);ax.invert_yaxis();ax.set_xlim(0,115)
ax.axvline(10,color=GOLD,lw=1.2,ls="--")
ax.set_title("迁移阶段（10 分钟为日常目标）",loc="left",pad=10,fontsize=12)
for i,v in enumerate(vals):ax.text(v/60+1.4,i,fmt(v),va="center",fontsize=9.5)
ax.set_xlabel("工作流耗时（分钟）");style(ax)
v2=[runs["597"]["elapsed_s"],runs["605"]["elapsed_s"],runs["607"]["elapsed_s"],rel["elapsed_s"]]
lbl2=["#597 UI","#605 main","#607 文档","v0.0.2 发布"]
y=np.arange(len(v2));ap.barh(y,np.array(v2)/60,color=[TEAL,BLUE,TEAL,GOLD],height=.55,zorder=3)
ap.set_yticks(y,lbl2);ap.invert_yaxis();ap.set_xlim(0,32)
ap.set_title("最终路由及实际发布",loc="left",pad=10,fontsize=12)
for i,v in enumerate(v2):ap.text(v/60+.45,i,fmt(v),va="center",fontsize=9.5)
ap.set_xlabel("工作流耗时（分钟）");style(ap)
save(fig,"05-ci-observed-durations.png")
