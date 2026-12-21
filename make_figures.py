import json, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
D = json.load(open("results_data.json"))
plt.rcParams.update({"font.family":"serif","font.serif":["Liberation Serif","Times New Roman","DejaVu Serif"],
 "font.size":7.5,"axes.linewidth":0.6,"axes.edgecolor":"#666666","axes.labelcolor":"#191919","xtick.color":"#191919","ytick.color":"#191919",
 "pdf.fonttype":42,"hatch.linewidth":0.5})
C = ["#257de0","#f47230","#00b894","#f2a600"]      # validated categorical slots 1-4 (light surface)
H = ["","//","\\\\","xx"]                            # texture: identity survives grayscale print
GRID = "#e3e3e3"
def style(ax):
    for s in ("top","right"): ax.spines[s].set_visible(False)
    ax.grid(axis="y",color=GRID,lw=0.5); ax.set_axisbelow(True); ax.tick_params(length=2,width=0.5)

fig, axs = plt.subplots(1,3,figsize=(7.16,2.45),gridspec_kw={"width_ratios":[1.45,1,1.05],"wspace":0.34})
# (a) F1 per element and approach
ax=axs[0]; style(ax)
els=[("class","Class"),("attr","Attr."),("meth","Meth."),("rel","Rel."),("rel_soft","Rel.\n(soft)")]
names=list(D["approaches"]); w=0.2
for i,n in enumerate(names):
    xs=[j+(i-1.5)*w for j in range(len(els))]
    ax.bar(xs,[D["approaches"][n][k] for k,_ in els],w*0.86,color=C[i],edgecolor="#191919",linewidth=0.4,hatch=H[i],label=["B1 rules","B2 zero-shot","B3 structured","B4 proposed"][i])
ax.set_xticks(range(len(els))); ax.set_xticklabels([l for _,l in els]); ax.set_ylim(0,1.12); ax.set_yticks([0,0.2,0.4,0.6,0.8,1.0]); ax.set_ylabel("F1-score")
ax.set_title("(a) Extraction quality by element",fontsize=7.5,loc="left")
ax.legend(fontsize=5.6,ncol=2,frameon=False,loc="upper right",handlelength=1.4,columnspacing=0.8,borderaxespad=0.1)
# (b) quality-latency
ax=axs[1]; style(ax); ax.grid(axis="x",color=GRID,lw=0.5)
col={"Mistral":C[0],"LLaMA":C[1],"Phi-3":C[2]}
for r in D["llms"]:
    m="o" if r["prompt"]=="Zero-shot" else "s"
    ax.scatter(r["time"],r["rel"],s=34,marker=m,color=col[r["llm"]],edgecolor="#191919",linewidth=0.6,zorder=3,
               facecolor=col[r["llm"]] if m=="s" else "white")
    if m=="o": ax.scatter(r["time"],r["rel"],s=34,marker="o",facecolor="white",edgecolor=col[r["llm"]],linewidth=1.6,zorder=4)
    if r["prompt"]=="Few-shot": ax.annotate(r["llm"],(r["time"],r["rel"]),xytext=(-27,2) if r["llm"]=="Phi-3" else (4,3),textcoords="offset points",fontsize=6.3)
for l in ("Mistral","LLaMA","Phi-3"):
    p=[r for r in D["llms"] if r["llm"]==l]; ax.plot([x["time"] for x in p],[x["rel"] for x in p],color=col[l],lw=1,zorder=2)
ax.set_xlabel("Time per requirement (s)"); ax.set_ylabel("Relation F1"); ax.set_xlim(1.8,5.2); ax.set_ylim(0.55,0.76)
ax.set_title("(b) Quality vs. latency",fontsize=7.5,loc="left")
ax.legend(handles=[Line2D([],[],marker="o",ls="",mfc="white",mec="#191919",label="zero-shot",ms=4.5),Line2D([],[],marker="s",ls="",mfc="#888888",mec="#191919",label="few-shot",ms=4.5)],
          fontsize=6,frameon=False,loc="lower right",handletextpad=0.2,borderaxespad=0.1)
# (c) ablation
ax=axs[2]; style(ax)
ab=D["ablation"]; names=list(ab); w=0.36
ax.bar([i-w/2 for i in range(4)],[ab[n]["struct"] for n in names],w*0.9,color=C[0],edgecolor="#191919",linewidth=0.4,label="Struct. cons.")
ax.bar([i+w/2 for i in range(4)],[ab[n]["svr"] for n in names],w*0.9,color=C[1],edgecolor="#191919",linewidth=0.4,hatch="//",label="SVR")
ax.set_xticks(range(4)); ax.set_xticklabels(["A1","A2","A3","A4"]); ax.set_ylim(0,112); ax.set_ylabel("%")
ax.set_title("(c) Ablation",fontsize=7.5,loc="left")
ax.legend(fontsize=6,ncol=2,frameon=False,loc="upper left",handlelength=1.4,columnspacing=0.8,borderaxespad=0.1)
fig.savefig("fig_results.pdf",bbox_inches="tight"); fig.savefig("fig_results.png",dpi=200,bbox_inches="tight")
