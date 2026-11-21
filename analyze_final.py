import argparse, ast, csv, json, subprocess
from pathlib import Path
import cv2, numpy as np
from scipy.ndimage import binary_fill_holes
from scipy.optimize import linear_sum_assignment
from skimage.filters import apply_hysteresis_threshold
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

parser=argparse.ArgumentParser(description='Post-lock object analysis; reads but never modifies the repository or dataset.')
parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parent)
parser.add_argument('--dataset',type=Path,default=None)
parser.add_argument('--output',type=Path,default=None)
args=parser.parse_args()
R=args.repo.resolve()
D=(args.dataset or R/'dataset'/'Fluo-N2DH-GOWT1').resolve()
W=(args.output or R.parent/'cell_count_analysis').resolve()
assert W!=R and R not in W.parents and W!=D and D not in W.parents, 'Choose an output directory outside repo and dataset'
W.mkdir(parents=True,exist_ok=True)
lock='d9bb39f'
def git(*args):return subprocess.check_output(['git','-C',str(R),*args])
for f in ('main.ipynb','final_pipeline.json','test_predictions_locked.csv'):
    assert (R/f).read_bytes()==git('show',f'{lock}:{f}')
assert (R/'selected_frames.csv').read_bytes()==git('show','d746f4b:selected_frames.csv')
n=json.loads(git('show',f'{lock}:main.ipynb'))
names={'apply_log_transformation','segment_cells_multibranch','evaluate_object_matches','apply_gamma'}
for i in (135,144,230,234):
    tree=ast.parse(''.join(n['cells'][i]['source']))
    for node in tree.body:
        if isinstance(node,ast.FunctionDef) and node.name in names:
            exec(compile(ast.Module(body=[node],type_ignores=[]),'<locked notebook>','exec'))
def rows(f):return list(csv.DictReader((R/f).open()))
locked=rows('test_predictions_locked.csv')
results=rows('test_results.csv')
validation=[r for r in rows('validation_results.csv') if r['pipeline']=='C']
def marker_coverage(im,mask,gt):
    """Matula et al. Eq. 2: strict majority of a reference marker.

    Official graph matching permits several references to map to one computed
    label. For a one-to-one detection F1 we retain the strongest qualifying
    reference for that label and count the rest separately as split errors.
    No such split errors are assumed in advance.
    """
    n,labels=cv2.connectedComponents(mask.astype('uint8'),connectivity=8)
    ids=[int(g) for g in np.unique(gt) if g>0]
    hits={}; overlaps={}; intensities={}
    for g in ids:
        region=gt==g
        ps,ns=np.unique(labels[region],return_counts=True)
        overlaps[g]=set(int(p) for p in ps if p>0)
        area=int(region.sum())
        q=[(int(p),int(k),area) for p,k in zip(ps,ns) if p>0 and 2*int(k)>area]
        assert len(q)<=1
        if q:
            p,k,a=q[0]
            hits.setdefault(p,[]).append((g,k/a))
        intensities[g]=float(np.median(im[region]))
    matches={max(gs,key=lambda x:(x[1],-x[0]))[0]:p for p,gs in hits.items()}
    splits=sum(len(gs)-1 for gs in hits.values())
    miss=set(ids)-set(matches)
    no={g for g in miss if not overlaps[g]}
    multi={p for p in range(1,n) if sum(p in v for v in overlaps.values())>1}
    tp=len(matches);fp=n-1-tp;fn=len(ids)-tp
    assert fp-fn==n-1-len(ids)
    return dict(coverage_TP=tp,coverage_FP=fp,coverage_FN=fn,coverage_FN_noOverlap=len(no),
                coverage_FN_overlap=len(miss-no),coverage_splits=splits,
                multi_components=len(multi)),matches,miss,no,intensities

all_records=[]; test_intensity={'no_overlap':[],'matched':[],'partial':[]}
intensity_equivalence=[]; geometry={}
records=[]; panels={}
for r in locked:
    f=int(r['frame'])
    im=cv2.imread(str(D/'02'/r['filename']),0)
    out=segment_cells_multibranch(im)
    assert out['count']==int(r['pipeline_C_predicted']),f
    baseline=cv2.connectedComponents(cv2.threshold(im,0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)[1],connectivity=8)[0]-1
    assert baseline==int(r['baseline_predicted'])
    gt=cv2.imread(str(D/'02_GT'/'TRA'/f'man_track{f:03d}.tif'),-1)
    ids=np.unique(gt); ids=ids[ids>0]
    mask=out['mask'].astype('uint8')
    _,labels=cv2.connectedComponents(mask,connectivity=8)
    ev=evaluate_object_matches(mask,gt)
    matched={g for g,p,iou in ev['matches']}
    overlaps={int(g):set(np.unique(labels[gt==g]))-{0} for g in ids}
    multi={p for p in range(1,out['count']+1) if sum(p in v for v in overlaps.values())>1}
    miss=set(int(g) for g in ids)-matched
    no={g for g in miss if not overlaps[g]}
    overlap=miss-no
    merge={g for g in overlap if overlaps[g]&multi}
    assert len(overlap)+len(no)==ev['FN']
    assert ev['FP']-ev['FN']==out['count']-len(ids)
    recorded=next(x for x in results if int(x['frame'])==f and x['pipeline']=='C')
    assert len(ids)==int(recorded['reference'])
    coverage,c_match,c_miss,c_no,intensities=marker_coverage(im,mask,gt)
    assert c_no==no and coverage['multi_components']==len(multi)
    for g,v in intensities.items():
        test_intensity['no_overlap' if g in c_no else 'matched' if g in c_match else 'partial'].append(v)
    entry=dict(frame=f,reference=len(ids),predicted=out['count'],TP=ev['TP'],FP=ev['FP'],FN=ev['FN'],FN_noOverlap=len(no),FN_overlap=len(overlap),FN_overlap_multi=len(merge),FN_overlap_other=len(overlap-merge),multi_components=len(multi))
    entry.update(coverage)
    records.append(entry)
    all_records.append(dict(group='Test',block=int(r['test_block']),**entry))
    if f in [57,36,79]:
        panels[f]=(im,mask,gt,c_miss,c_no,merge,entry)
with (W/'test_object_audit.csv').open('w') as file:
    writer=csv.DictWriter(file,fieldnames=records[0],lineterminator='\n');writer.writeheader();writer.writerows(records)
print(records)
print('totals', {k:sum(x[k] for x in records) for k in records[0] if k!='frame'})
print('TEST raw TRA-region median intensities by class:',{k:(len(v),float(np.median(v)) if v else None) for k,v in test_intensity.items()})
for group,frames in [('Development',[3,4,6,14,35,59,60,62,65,68]),('Validation',[int(r['frame'][1:]) for r in validation])]:
    for f in frames:
        im=cv2.imread(str(D/'01'/f't{f:03d}.tif'),0)
        gt=cv2.imread(str(D/'01_GT'/'TRA'/f'man_track{f:03d}.tif'),-1)
        out=segment_cells_multibranch(im); mask=out['mask'].astype('uint8')
        ref=int(np.count_nonzero(np.unique(gt)>0))
        pred=out['count']
        if group=='Validation':
            rec=next(r for r in validation if int(r['frame'][1:])==f)
            assert (ref,pred)==(int(rec['reference']),int(rec['predicted']))
        if group=='Development':
            t04,m04=cv2.threshold(cv2.equalizeHist(im),0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)
            t10,m10=cv2.threshold(apply_log_transformation(im),0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)
            intensity_equivalence.append(dict(frame=f,Y04_otsu=t04,Y10_otsu=t10,different_pixels=int(np.count_nonzero(m04!=m10))))
            if f==3:
                dimensions=[]
                for g in np.unique(gt):
                    if not g: continue
                    yy,xx=np.where(gt==g)
                    dimensions.append(dict(id=int(g),width=int(np.ptp(xx))+1,height=int(np.ptp(yy))+1,area=len(yy)))
                geometry={'frame':f,'markers':len(dimensions),'equal_width_height':sum(x['width']==x['height'] for x in dimensions),'example_45x45_area1649':sum(x['width']==x['height']==45 and x['area']==1649 for x in dimensions)}
        ev=evaluate_object_matches(mask,gt)
        cov,_,_,_,_=marker_coverage(im,mask,gt)
        no=cov['coverage_FN_noOverlap']
        assert ev['FP']-ev['FN']==pred-ref
        all_records.append(dict(group=group,block='',frame=f,reference=ref,predicted=pred,TP=ev['TP'],FP=ev['FP'],FN=ev['FN'],FN_noOverlap=no,FN_overlap=ev['FN']-no,FN_overlap_multi='',FN_overlap_other='',**cov))
with (W/'object_audit_all.csv').open('w') as file:
    writer=csv.DictWriter(file,fieldnames=all_records[0],lineterminator='\n');writer.writeheader();writer.writerows(all_records)
summary={}
for group in ('Development','Validation','Test'):
    rr=[r for r in all_records if r['group']==group]
    metrics={k:sum(int(r[k]) for r in rr) for k in ['reference','predicted','TP','FP','FN','FN_noOverlap','FN_overlap','coverage_TP','coverage_FP','coverage_FN','coverage_FN_noOverlap','coverage_FN_overlap','coverage_splits','multi_components']}
    metrics['IoU_F1']=2*metrics['TP']/(metrics['reference']+metrics['predicted'])
    metrics['coverage_F1']=2*metrics['coverage_TP']/(metrics['reference']+metrics['predicted'])
    summary[group]=metrics
assert [summary['Development'][k] for k in ('TP','FP','FN')]==[152,87,69]
print('summary',summary)
with (W/'object_audit_summary.json').open('w') as file:
    json.dump({'groups':summary,'test_TRA_region_median_intensity':{k:{'n':len(v),'median':float(np.median(v)) if v else None} for k,v in test_intensity.items()},'Y04_Y10_development':intensity_equivalence,'t003_TRA_geometry':geometry},file,indent=2)
fig,ax=plt.subplots(2,1,figsize=(9,3.9),sharex=True,layout='constrained',gridspec_kw={'height_ratios':[1.4,1]})
xx=np.arange(15)
for i in range(0,15,5):
    sl=slice(i,i+5); ax[0].plot(xx[sl],[x['reference'] for x in records[sl]],'o-',color='#333333',label='Referans (TRA)' if i==0 else None)
    ax[0].plot(xx[sl],[x['predicted'] for x in records[sl]],'s--',color='#087e8b',label='Pipeline C' if i==0 else None)
    ax[1].plot(xx[sl],[int(x['baseline_predicted']) for x in locked[sl]],'d-',color='#9b531e',label='Baseline' if i==0 else None)
for a in ax:
    a.grid(alpha=.25);a.legend(loc='best',fontsize=9);a.axvline(4.5,color='.7',ls=':');a.axvline(9.5,color='.7',ls=':')
ax[0].set_ylabel('Hücre sayısı');ax[1].set_ylabel('Bileşen sayısı');ax[1].set_xlabel('Test karesi');ax[1].set_xticks(xx,[x['frame'] for x in records]);fig.savefig(W/'test_plot.png',dpi=220);plt.close(fig)
fig,axes=plt.subplots(1,3,figsize=(12,4.8),layout='constrained')
for a,f in zip(axes,[57,36,79]):
    im,mask,gt,miss,no,merge,e=panels[f]
    a.imshow(im,cmap='gray',vmin=0,vmax=max(1,np.percentile(im,99.5)))
    a.contour(mask,levels=[.5],colors=['#00e1ff'],linewidths=.55)
    for g in np.unique(gt)[1:]:
        yy,xx=np.where(gt==g)
        col='#ffab40' if int(g) in no else '#ff5bd4' if int(g) in miss else '#a1ff6b'
        a.contour(gt==g,levels=[.5],colors=[col],linewidths=.5)
        a.text(xx.mean(),yy.mean(),str(g),fontsize=4.5,color=col,ha='center',va='center')
    a.set_title(f"t{f:03d}  |  Ref. {e['reference']} / C {e['predicted']}\nFN: {e['coverage_FN']} (örtüşmesiz: {e['coverage_FN_noOverlap']})",fontsize=10);a.axis('off')
fig.legend(handles=[Line2D([0],[0],color=c,label=t) for c,t in [('#00e1ff','C konturu'),('#a1ff6b','Eşleşen TRA'),('#ff5bd4','FN örtüşmeli'),('#ffab40','FN örtüşmesiz')]],loc='outside lower center',ncol=4,fontsize=9)
fig.savefig(W/'test_overlay.png',dpi=250);plt.close(fig)
# Morphology crop (fixed t003 300 x 300 representative region).
img=cv2.imread(str(D/'01'/'t003.tif'),0)
control=cv2.threshold(cv2.GaussianBlur(apply_gamma(img,2.0),(7,7),0),0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)[1]
fig,axes=plt.subplots(2,3,figsize=(8,4.9),layout='constrained')
for a,(title,op,size) in zip(axes.ravel(),[('Kontrol',None,3),('Aşındırma 3×3',cv2.MORPH_ERODE,3),('Genişletme 3×3',cv2.MORPH_DILATE,3),('Açma 3×3',cv2.MORPH_OPEN,3),('Kapama 3×3',cv2.MORPH_CLOSE,3),('Kapama 5×5',cv2.MORPH_CLOSE,5)]):
    m=control if op is None else cv2.morphologyEx(control,op,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(size,size)))
    a.imshow(m[150:450,0:300],cmap='gray',vmin=0,vmax=255);a.set_title(title,fontsize=10);a.axis('off')
fig.savefig(W/'morph.png',dpi=220);plt.close(fig)
