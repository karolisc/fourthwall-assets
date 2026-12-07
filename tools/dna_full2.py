from PIL import Image
import numpy as np, json, os, re, sys

# Data lives in the repo, two levels above this script, so the tools work from
# any clone location (the captures folder and build_guide/ are resolved the same
# way). Captures live in assets/build_guide_support/, the folder the project
# already uses for its own sample screenshot; the upstream PNGs there are assets,
# not captures, and the tools never read or rewrite them.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUPPORT_DIR = os.path.join(ROOT, 'assets', 'build_guide_support')
CAPTURE_SCHEMA = re.compile(r'^(\d+)x(\d+) (\d+)x(\d+) ui(\d{3})(-[a-z])?\.png$')
bd=json.load(open(ROOT+'/build_guide/build-dna.json'))
DNAS=list(bd.keys()); KEYN=list(bd.values())
SEEDS=np.array(json.load(open(ROOT+'/build_guide/build-seed-pixels.json')),dtype=np.float64)
s0=SEEDS[:,0]; t0=SEEDS[:,1]
# token code map must match cell_codes: 0R 1r 2X 3G 4g 5- 6b 7B 8* 9=
LUT=np.full(256,-1,dtype=np.int8)
for ch,ix in {'R':0,'r':1,'X':2,'G':3,'g':4,'-':5,'b':6,'B':7,'*':8,'=':9}.items():
    LUT[ord(ch)]=ix
KD=np.array([LUT[np.frombuffer(d.encode(),dtype=np.uint8)] for d in DNAS],dtype=np.int8)  # 121x4280

def cell_codes(a, ox_img, pitch_x, oy_img, pitch_y, seed_scale, swap=True):
    """Tokenize the 40 grid cells into 4280-char codes, 4 chars per seed pixel.

    swap=True reproduces the page's getPerkPixel bookkeeping, where the 'green'
    and 'blue' roles are exchanged relative to getImageData order - the dictionary
    was built with the same exchange, so recognition only lines up with swap=True.
    swap=False gives the plain getImageData order and is used by the regression
    test to show how much of the score depends on that exchange.
    """
    h,w,_=a.shape
    codes=np.empty((40,4280),dtype=np.int8)
    for i in range(40):
        r,c=divmod(i,8)
        xs=np.clip(np.floor(ox_img + pitch_x*c + s0*seed_scale).astype(np.int64),0,w-1)
        ys=np.clip(np.floor(oy_img + pitch_y*r + t0*seed_scale).astype(np.int64),0,h-1)
        px=a[ys,xs]
        R=px[:,0].astype(np.int16);Gm=px[:,1].astype(np.int16);Bm=px[:,2].astype(np.int16)
        if swap:
            # page swaps: 'green'=Bm, 'blue'=Gm  (getPerkPixel bug, dictionary built same way)
            G=Bm; B=Gm
        else:
            G=Gm; B=Bm
        cR=np.where((R>G)&(R>B),0,np.where(((R>G)&(R<B))|((R<G)&(R>B)),1,2))
        cG=np.where((G>R)&(G>B),3,np.where(((G>R)&(G<B))|((G<R)&(G>B)),4,2))
        cB=np.where((B>R)&(B>G),7,np.where(((B>R)&(B<G))|((B<R)&(B>G)),6,2))
        eq=(R==G)&(G==B)
        cD=np.where(eq&(R<=30),8,np.where(eq,9,5))
        codes[i,0::4]=cR; codes[i,1::4]=cG; codes[i,2::4]=cB; codes[i,3::4]=cD
    return codes

def score_img(a, ox_img, pitch_x, oy_img, pitch_y, seed_scale, topk=8, swap=True):
    codes=cell_codes(a,ox_img,pitch_x,oy_img,pitch_y,seed_scale,swap=swap)
    dist=np.empty((121,40),dtype=np.int32)
    for j in range(40):
        dist[:,j]=(KD != codes[j]).sum(axis=1)
    mind=dist.min(axis=0); arg=dist.argmin(axis=0)
    uniq=len(set(KEYN[i] for i in arg))
    amb=int((np.partition(dist,1,axis=0)[1,:] - mind <= 40).sum())
    return mind.mean(), mind.max(), uniq, amb, [KEYN[i] for i in arg]

def cell_distances(a, ox_img, pitch_x, oy_img, pitch_y, seed_scale, swap=True):
    """Full 121x40 distance matrix for one alignment (used by tests/cells_report)."""
    codes=cell_codes(a,ox_img,pitch_x,oy_img,pitch_y,seed_scale,swap=swap)
    dist=np.empty((121,40),dtype=np.int32)
    for j in range(40):
        dist[:,j]=(KD != codes[j]).sum(axis=1)
    return dist

def capture_settings(name):
    """Parse the capture naming schema: '<system> <in-game> ui<scale>[-variant].png'.

    The tokens are the capture facts the tools need, and they determine the grid
    geometry for that screenshot:
      shot scale  = screenshot height / in-game height  (Windows upscale)
      icon pitch  = 0.68 * ui% * shot scale     (verified: 200% -> 136 px in game space)
      row pitch   = 0.76 * ui% * shot scale
      seed scale  = (ui% / 200) * shot scale
    """
    m = CAPTURE_SCHEMA.match(name)
    if not m:
        raise ValueError(f'{name!r} does not follow the capture naming schema '
                         '"<system res> <in-game res> ui<scale>.png"')
    sw, sh_, gw, gh, ui, variant = m.groups()
    scale = (int(ui) / 200.0)          # 1.0 at the page's own 200% UI calibration
    return dict(system=(int(sw), int(sh_)), game=(int(gw), int(gh)), ui=int(ui),
                variant=(variant[1:] if variant else ''),   # '-b' -> 'b', no suffix -> ''
                upscale=None, scale=scale,
                pitch_x=136.0 * scale, pitch_y=152.0 * scale)

def capture_dir():
    """Where the captures live: assets/build_guide_support/, the folder the
    project already uses for its own sample screenshot. The old k_sample/
    symlink to this folder was retired 2026-12-04: the back-compat rule it
    cited protects the project's own PNG names (sample.png et al.), not an
    old folder path, and the tools resolve captures from the schema instead.
    """
    return SUPPORT_DIR

def captures():
    """Every schema-named capture in the captures folder, sorted by name. A file
    name records the capture settings (<system res> <in-game res> ui<scale>), so
    the tools never need a hard-coded screenshot name: drop a new capture in and
    it gets measured. The project's own PNGs in the same folder are assets, not
    captures, and are skipped here."""
    return sorted(f for f in os.listdir(capture_dir())
                  if f.lower().endswith('.png') and CAPTURE_SCHEMA.match(f))

def upstream_pngs():
    """The project's PNGs in the same folder that are not captures (sample.png,
    ratings.png, rating-frame.png). Their names are the contract build-guide.html
    links them by; nothing in tools/ reads or rewrites them."""
    return sorted(f for f in os.listdir(capture_dir())
                  if f.lower().endswith('.png') and not CAPTURE_SCHEMA.match(f))

if __name__=='__main__':
    for name in (sys.argv[1:] or captures()):
        a=np.asarray(Image.open(os.path.join(capture_dir(),name)).convert('RGB')).astype(np.uint8)
        h,w=a.shape[:2]
        cs=capture_settings(name)
        up=h/cs['game'][1]             # shot height / in-game height
        print(f'===== {name} | shot {w}x{h} | in-game {cs["game"][0]}x{cs["game"][1]}'
              f' | ui {cs["ui"]}% | upscale {up:.2f} =====',flush=True)
        cands=[]
        # Two geometry hypotheses, each with the origin that hypothesis implies:
        #   name  : what the file name claims  -> scale (ui/200) * (shot h / in-game h),
        #           grid at the 1440-calibration origin scaled by the same upscale
        #   page  : what build-guide.html samples -> imageScaler = shot h / 1440 applied
        #           to xOffsets[0]/yOffsets[0] and to every seed offset
        #   zoom* : the historical 175/200/250% ladder, for reproducing old measurements
        # A capture is readable exactly when 'name' and 'page' agree. 'name' winning
        # alone says the capture settings describe a grid the page can still walk;
        # only 'page'/'zoom*' scoring says the grid is not where the name says it is.
        page_scale = h / 1440.0
        layouts = [('name', cs['scale'] * up, up), ('page', page_scale, page_scale)]
        layouts += [(f'zoom{z}', page_scale * z / 200.0, page_scale) for z in (175, 200, 250)]
        print('  layouts tried: ' + ', '.join(f'{lab}@{sc:.3f}' for lab, sc, _ in layouts), flush=True)
        for lab, sc, origin_scale in layouts:
            pitch_x=136.0*sc; pitch_y=152.0*sc
            seen=set()      # dedupe the two origin windows for THIS layout only
            # the panel's top-left corner, around both nominal origins the page uses
            # for a 1440-tall layout (1160,674) and (1100,600), scaled the same way
            for nomx,nomy in ((1160.0,674.0),(1100.0,600.0)):
                for ox in np.arange(nomx*origin_scale-110,nomx*origin_scale+111,14):
                    for oy in np.arange(nomy*origin_scale-110,nomy*origin_scale+111,14):
                        if (ox,oy) in seen: continue
                        seen.add((ox,oy))
                        s=score_img(a,ox,pitch_x,oy,pitch_y,sc)
                        cands.append((round(float(s[0]),1),lab,int(ox),int(oy),round(pitch_x,1),s[2],s[3],round(sc,3)))
        cands.sort(key=lambda x:x[0])
        print('  top8 (avgMin,layout,ox,oy,pitchX,uniq,amb,scale) image-space:',flush=True)
        for s in cands[:8]: print('   ',s,flush=True)
        best=cands[0]
        m,mx,u,amb,picks=score_img(a,best[2],best[4],best[3],best[4]*152/136,best[7])
        print(f'  BEST layout {best[1]}: avgMin {m:.1f} maxMin {mx:.1f} uniq {u} amb {amb}')
        print('   picks:',picks,flush=True)
