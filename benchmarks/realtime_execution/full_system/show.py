import json,sys
for f in sys.argv[1:]:
    r=json.load(open(f+'/result.json')); print('==',f)
    for k in ('mbit','step_to_arm_ms','arm_state_age_ms','arm_commands_hz','step_to_command_ms','step_to_thrusters_ms','command_gap_ms','nav_gap_ms','image_to_pose_ms','pose_hz','detections_hz','image_to_detection_ms','viewer_hz','viewer_ms'):
        if k in r: print('  ',k,r[k])
    for h in ('pi4','pi5'):
        if r.get('loop_'+h):
            l=r['loop_'+h]; print('   loop',h,'hz',l['hz'],'miss',l['miss'],{k:list(l[k].values()) for k in ('wake','run','update','write') if k in l})
    for h,v in r['host'].items(): print('  ',h,{k:v[k] for k in v if k!='each'}, v['each'] if len(v['each'])<6 else '')
