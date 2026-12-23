"""Godot wrappers (.tscn with LOD ranges), manifest of pivots, and the demo tunnel scene. usage: wrap.py ASSETS"""
import sys,os,json,struct,glob,numpy as np
A=sys.argv[1]
def gl(p): b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; return json.loads(b[20:20+n])
def q2m(q): x,y,z,w=q; return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
man={}
for sub in('environments/mine','props','machinery','player/arms'):
    for p in sorted(glob.glob(f'{A}/{sub}/pc/*.glb')):
        n=os.path.basename(p)[:-4]; J=gl(p); lo=np.full(3,9e9); hi=-lo; tris={}; piv=[]
        def go(i,R,t,path):
            global lo,hi
            d=J['nodes'][i]; t2=R@np.array(d.get('translation',[0,0,0]))+t; R2=R@q2m(d.get('rotation',[0,0,0,1])); path=path+[d['name']]
            if 'mesh' in d and '_LOD' in d['name']:
                k='LOD'+d['name'][-1]
                for pr in J['meshes'][d['mesh']]['primitives']:
                    a=J['accessors'][pr['attributes']['POSITION']]; tris[k]=tris.get(k,0)+J['accessors'][pr['indices']]['count']//3
                    for c in np.ndindex(2,2,2): v=R2@np.where(np.array(c)==1,a['max'],a['min'])+t2; lo=np.minimum(lo,v); hi=np.maximum(hi,v)
            if d.get('extras'): piv.append(dict(node='/'.join(path),**d['extras']))
            for c in d.get('children',[]): go(c,R2,t2,path)
        go(0,np.eye(3),np.zeros(3),[]); sz=hi-lo; r=float(np.linalg.norm(sz)); man[n]=dict(folder=sub,size_m=sz.round(3).tolist(),bounds_min=lo.round(3).tolist(),triangles=tris,collision_shapes=sum('convcol' in x['name'] for x in J['nodes']),nodes=piv)
        for pl,k in(('pc',1.),('android',.5)):
            d0=float(np.clip(2.5+2.2*r,3,12)*k); d1=d0*2.6; cull=0 if r>2.5 else round(d1*3.2,1); nm=J['nodes'][0]['name']
            open(f'{A}/{sub}/{pl}/{n}.tscn','w').write(f'[gd_scene load_steps=3 format=3]\n\n[ext_resource type="PackedScene" path="res://assets/{sub}/{pl}/{n}.glb" id="1"]\n[ext_resource type="Script" path="res://assets/scripts/lod_group.gd" id="2"]\n\n[node name="{nm}" type="Node3D"]\nscript = ExtResource("2")\ndistances = PackedFloat32Array({d0:.1f}, {d1:.1f})\ncull_distance = {cull}\n\n[node name="Model" parent="." instance=ExtResource("1")]\n')
json.dump(man,open(f'{A}/environments/mine/props_manifest.json','w'),ensure_ascii=False,indent=1)
# ---------------------------------------------------------------- first-person arms scene
def arms():
    import arms as Ar,armrig as Gr
    C=np.array([[1,0,0],[0,0,1],[0,-1,0]],float); m4=lambda R,p:np.vstack([np.c_[R,p],[0,0,0,1]]); C4=m4(C,[0,0,0]); obj=np.array([[0,0,-1],[0,1,0],[1,0,0]],float); mir=obj.T
    X={'grip_L':m4(mir@Gr.ax((1,0,0),-14),Gr.M@Gr.PALM),'grip_R':m4(obj,Gr.PALM),'wristtwist_L':m4(Gr.ax((0,0,1),90),Gr.M@(Ar.EL+[0,.142,.0590]))}
    for pl,lod in(('pc',0),('android',0)):
        J=gl(f'{A}/player/arms/player_arms_{pl}.glb'); W={}
        def walk(i,M):
            d=J['nodes'][i]; M=M@m4(q2m(d.get('rotation',[0,0,0,1])),d.get('translation',[0,0,0])); W[d['name']]=M; [walk(c,M) for c in d.get('children',[])]
        [walk(i,np.eye(4)) for i in J['scenes'][0]['nodes']]; tf={}
        for b,T in X.items(): L=np.linalg.inv(W[b])@(C4@T@np.linalg.inv(C4)); tf[b]='Transform3D('+', '.join(f'{v:.6g}' for v in [*L[:3,:3].ravel(),*L[:3,3]])+')'
        ix={d['name']:k for k,d in enumerate(J['nodes'][j] for j in J['skins'][0]['joints'])}; R=f'res://assets/player/arms/{pl}'
        s=f'[gd_scene load_steps=5 format=3]\n\n[ext_resource type="PackedScene" path="res://assets/player/arms/player_arms_{pl}.glb" id="1"]\n[ext_resource type="Script" path="res://assets/scripts/player_arms.gd" id="2"]\n[ext_resource type="PackedScene" path="{R}/flashlight.tscn" id="3"]\n[ext_resource type="PackedScene" path="{R}/wristwatch.tscn" id="4"]\n\n[node name="PlayerArms" type="Node3D"]\nscript = ExtResource("2")\nlod = {lod}\n\n[node name="Model" parent="." instance=ExtResource("1")]\n'
        def sock(n,b,ch): return f'\n[node name="{n}" type="BoneAttachment3D" parent="."]\nbone_name = "{b}"\nbone_idx = {ix[b]}\nuse_external_skeleton = true\nexternal_skeleton = NodePath("../Model/PlayerArms/Skeleton3D")\n'+ch.replace('@T',tf[b])
        s+=sock('FlashlightSocket','grip_L','\n[node name="Flashlight" parent="FlashlightSocket" instance=ExtResource("3")]\ntransform = @T\n\n[node name="Beam" type="SpotLight3D" parent="FlashlightSocket/Flashlight"]\ntransform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.098, -0.1)\nlight_color = Color(1, 0.93, 0.8, 1)\nlight_energy = 5.0\nspot_range = 14.0\nspot_angle = 27.0\nspot_angle_attenuation = 0.7\nshadow_enabled = '+('true' if pl=='pc' else 'false')+'\n')
        s+=sock('WatchSocket','wristtwist_L','\n[node name="Wristwatch" parent="WatchSocket" instance=ExtResource("4")]\ntransform = @T\n')+sock('ItemSocket','grip_R','\n[node name="Item" type="Marker3D" parent="ItemSocket"]\ntransform = @T\n')
        open(f'{A}/player/arms/player_arms_{pl}.tscn','w').write(s)
arms()
# ---------------------------------------------------------------- demo scene
def T(p,yaw=0,rx=0): a,b=np.radians(yaw),np.radians(rx); Y=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]]); X=np.array([[1,0,0],[0,np.cos(b),-np.sin(b)],[0,np.sin(b),np.cos(b)]]); M=Y@X; return 'Transform3D('+', '.join(f'{v:.5g}' for v in [*M.ravel(),*p])+')'
D=[]; add=lambda n,p,yaw=0,rx=0:D.append((n,p,yaw,rx))
for i in range(4): add('tunnel_segment_4m_'+'ab'[i%2],(0,0,-4*i))
for i in range(6): add('rail_straight_2m',(0,.0,1-2*i))
add('rail_broken',(0,0,-11))
for i in range(7): add('timber_frame',(0,0,1.5-2*i)); 
for z in(.5,-4.5,-6.5): add('timber_lagging_1m',(0,0,z))
add('minecart',(0,0,-4.6)); add('tunnel_collapse',(0,0,-13.2)); add('rock_rubble',(-.75,0,-10.3)); add('rock_medium_a',(.95,0,-3.6)); add('rock_medium_b',(-1.05,0,-6.2),60); add('rock_small',(.8,.03,-1.9))
add('timber_broken',(.55,.05,-9.6),40)
for z in(1,-1,-3,-5): add('pipe_straight_2m',(-1.13,1.62,z))
add('valve_wheel',(-1.05,.95,-2.5),90); 
for z in(.5,-2.5,-5.5): add('cable_bundle_3m',(1.02,1.78,z))
add('cable_torn_hanging',(.4,2.1,-7.6)); add('chain_hanging_1_5m',(-.45,2.1,-6.5)); add('lamp_bulkhead_cage',(0,2.1,-1.5)); add('lamp_bulkhead_cage',(0,2.1,-7.5)); add('lamp_fluorescent',(.35,2.15,-4.6))
add('electrical_panel',(1.08,.95,-.3),-90+180); add('telephone_mine',(1.13,1.35,-1.5),90); add('loudspeaker',(-1.02,1.95,-.5),-90)
add('barrel',(-.95,.03,.4)); add('crate_explosives',(-.93,.04,-.7),75); add('crate_explosives',(-.93,.32,-.68),82); add('cable_coil',(.9,.05,.6)); add('chain_pile',(.85,.06,-2.7)); add('radiometer',(-.93,.60,-.7),-70); add('lamp_floor_work',(.85,.04,-8.7),160)
U={}; out=[]; 
for n,*_ in D: U.setdefault(n,len(U)+1)
for pl in('pc','android'):
    h=''.join(f'[ext_resource type="PackedScene" path="res://assets/{man[n]["folder"]}/{pl}/{n}.tscn" id="{i}"]\n' for n,i in U.items()); m=len(U)+1
    s=f'[gd_scene load_steps={m+4} format=3]\n\n{h}[ext_resource type="PackedScene" path="res://assets/monsters/amphibian_miner/amphibian_miner_{pl}.tscn" id="{m}"]\n[ext_resource type="PackedScene" path="res://assets/player/arms/player_arms_{pl}.tscn" id="{m+1}"]\n\n[sub_resource type="Environment" id="env"]\nbackground_mode = 1\nbackground_color = Color(0.004, 0.006, 0.008, 1)\nambient_light_source = 2\nambient_light_color = Color(0.30, 0.38, 0.42, 1)\nambient_light_energy = 0.22\ntonemap_mode = 2\nfog_enabled = true\nfog_light_color = Color(0.05, 0.07, 0.075, 1)\nfog_density = 0.045\n\n[node name="DemoMineTunnel" type="Node3D"]\n\n[node name="WorldEnvironment" type="WorldEnvironment" parent="."]\nenvironment = SubResource("env")\n'
    c={}
    for n,p,y,x in D: c[n]=c.get(n,0)+1; s+=f'\n[node name="{n}_{c[n]}" parent="." instance=ExtResource("{U[n]}")]\ntransform = {T(p,y,x)}\n'
    for i,(p,col,e,r) in enumerate((((0,1.93,-1.5),'1, 0.78, 0.5',2.4,6.5),((0,1.93,-7.5),'1, 0.72, 0.42',1.7,6),((.35,2.0,-4.6),'0.72, 0.95, 0.85',1.0,4.5),((.75,.38,-9.2),'1, 0.85, 0.6',1.6,5))): s+=f'\n[node name="Light{i+1}" type="OmniLight3D" parent="."]\ntransform = {T(p)}\nlight_color = Color({col}, 1)\nlight_energy = {e}\nomni_range = {r}\nshadow_enabled = {"true" if pl=="pc" and i==0 else "false"}\n'
    s+=f'\n[node name="Miner" parent="." instance=ExtResource("{m}")]\ntransform = {T((-.05,.17,-8.6),180)}\n\n[node name="Camera3D" type="Camera3D" parent="."]\ntransform = {T((.15,1.55,1.7),2,-7)}\ncurrent = true\nfov = 75.0\nnear = 0.03\n\n[node name="PlayerArms" parent="Camera3D" instance=ExtResource("{m+1}")]\n'
    open(f'{A}/environments/mine/demo_mine_tunnel_{pl}.tscn','w').write(s)
print(len(man),'props')
