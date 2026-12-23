//! Managed source-order Wave/BackF consumer. BP owns its cache, tasks, FIFO
//! and normal returns; the host supplies an explicit controlled startup subset.
use super::*;
use super::semantic_calls::{add_root_block,dispatch_block,set_root_pc,initialize_program,prepare_services,state};

fn initialize(s:&mut RetainedSession)->Result<JsonValue,String>{
    let setup=prepare_services(s,1)?;
    let pins:JsonValue=serde_json::from_str(include_str!("../../source-wave-resource-pins-r03.json")).map_err(|e|e.to_string())?;
    let archive=PathBuf::from(json_string(&pins["data02400.arc"],"path")?);
    if fs::metadata(&archive).map_err(|e|e.to_string())?.len()!=json_u64(&pins["data02400.arc"],"bytes")?||sha256_file(&archive)?!=json_string(&pins["data02400.arc"],"sha256")?{return Err("wave image archive pin mismatch".into());}
    let resources=ResourceManager::from_authorized_files(PathBuf::from(GAME_ROOT),vec![(archive.clone(),File::open(archive).map_err(|e|e.to_string())?)]).map_err(|e|e.to_string())?;
    if !resources.register_composite_archive("data02xxx.arc",vec!["data02400.arc".into()]){return Err("wave composite archive registration failed".into());}
    s.api.source_resources=Some(resources);s.api.wave=Some(wave_graph::WaveGraph::default());
    let expected:JsonValue=serde_json::from_str(include_str!("../../source-wave-program-pins-r03.json")).map_err(|e|e.to_string())?;
    for name in ["scrgrp2","rplctrl","rplmngr"]{
        let raw=fs::read(PathBuf::from(ROOT).join("工程/涅布＊普拉斯/解包/sysprg.arc").join(format!("{name}._bp"))).map_err(|e|e.to_string())?;
        if expected[name]["sha256"].as_str()!=Some(sha256(&raw).as_str())||expected[name]["bytes"].as_u64()!=Some(raw.len()as u64){return Err(format!("wave BP pin mismatch {name}"));}
        let key=format!("sysprg.arc:{name}._bp");s.api.source_programs.insert(key.clone(),parse_bp_program(Some(key),&raw));
    }
    let grp2=s.api.source_programs["sysprg.arc:scrgrp2._bp"].clone();let grp2_init=initialize_program(s,grp2)?;
    s.vm.stack.extend([Value::Str("sysprg.arc".into()),Value::Str("rplmngr._bp".into()),Value::Int(0x400),Value::Int(0x4000),Value::Int(0x8000)]);
    set_root_pc(s,0x90)?;
    // Launch and its initialization contain no timed wait. Fail closed if the
    // original source ceases to return within this instruction boundary.
    let options=VmRunOptions{max_steps:1,trace:false,fail_on_stub:true,collect_diagnostics:true};
    for _ in 0..20000{
        if s.vm.current_program==s.root_index&&current_offset(&s.vm)==Some(0x91)&&s.vm.call_stack.is_empty(){break;}
        let r=s.vm.run_loaded(&mut s.api,&options);if r.stop_reason.is_fatal(){return Err(format!("RplMngr launch {:?}",r.recent_trace));}
    }
    if current_offset(&s.vm)!=Some(0x91){return Err("RplMngr launch did not return".into());}
    set_root_pc(s,0x80)?;let r=s.vm.run_loaded(&mut s.api,&VmRunOptions{max_steps:0x100000,trace:false,fail_on_stub:true,collect_diagnostics:true});
    if r.stop_reason.is_fatal(){return Err(format!("RplMngr initialization {:?}",r.recent_trace));}set_root_pc(s,0x1c)?;
    for (offset,slot)in [(0xa0,0x260),(0xb0,0x262),(0xc0,0x242),(0xd0,0x24e)]{
        let mut block=dispatch_block(offset,slot);block.pop();
        block.push(instruction(offset+8,0x80,"sys1",vec![0x80,0x5f],vec![BpOperand::U8(0x5f)]));
        block.push(instruction(offset+10,0x17,"ret",vec![0x17],vec![]));add_root_block(&mut s.vm,s.root_index,block);
    }
    add_root_block(&mut s.vm,s.root_index,vec![instruction(0xe0,0x80,"sys1",vec![0x80,0x4a],vec![BpOperand::U8(0x4a)]),instruction(0xe2,0x80,"sys1",vec![0x80,0x5f],vec![BpOperand::U8(0x5f)]),instruction(0xe4,0x17,"ret",vec![0x17],vec![])]);
    s.vm.memory[0x3f000..0x3f006].copy_from_slice(b"EF05A\0");
    Ok(json!({"setup":setup,"scrgrp2_init":grp2_init,"word66":1,"config260":[5,7,0],"z262":0,"startup_scope":"controlled source-default WORD1 and explicit original-call parameters; other IPL/user settings not observed"}))
}
fn start(s:&mut RetainedSession,stage:&str,offset:u32,cells:&[i32])->Result<(),String>{
    if s.semantic_pending||s.wave_idle_pending||!s.vm.call_stack.is_empty()||u32_at(&s.vm.memory,RING_DEPTH)?!=0{return Err("source job requires idle empty ring/stack".into());}
    put_u32(&mut s.vm.memory,RING_DEPTH,cells.len()as u32)?;for(i,v)in cells.iter().enumerate(){put_u32(&mut s.vm.memory,RING_CELL0+i*4,*v as u32)?;}
    set_root_pc(s,offset)?;s.wave_stage=stage.into();s.semantic_pending=true;Ok(())
}
fn end(stage:&str)->Result<u32,String>{Ok(match stage{"config260"=>0xaa,"config262"=>0xba,"drawbg"=>0xca,"wave"|"stop"|"restart"=>0xda,"pause"|"resume"=>0xe4,"fade"=>0x5a,_=>return Err("no pending wave job".into())})}
fn tick(s:&mut RetainedSession)->Result<JsonValue,String>{
    let started=Instant::now();
    let elapsed=s.semantic_clock.ok_or("wave clock absent")?.elapsed().as_millis()as u64;
    let delta=elapsed.saturating_sub(s.api.engine_ms);s.api.engine_ms+=delta;s.vm.advance_time_ms(delta);
    let options=VmRunOptions{max_steps:0x100000,trace:false,fail_on_stub:true,collect_diagnostics:true};let mut returns=Vec::new();
    for _ in 0..16{
        let pending=s.semantic_pending;let goal=if pending{end(&s.wave_stage)?}else{if !s.wave_idle_pending{set_root_pc(s,0x80)?;s.wave_idle_pending=true;}0x81};
        let r=s.vm.run_loaded(&mut s.api,&options);
        if r.stop_reason.is_fatal(){return Err(format!("source wave {:?} {}@{:?} {:?}",r.stop_reason,r.program,r.offset,r.recent_trace));}
        if let Some(error)=s.api.wave.as_ref().and_then(|w|w.pending_error.as_ref()){return Err(error.clone());}
        let done=s.vm.current_program==s.root_index&&current_offset(&s.vm)==Some(goal)&&s.vm.call_stack.is_empty();
        if done{
            if u32_at(&s.vm.memory,RING_DEPTH)?!=0{return Err("source wave return left unexpected ring result".into());}
            if pending{finish_source_slot(s)?;}else{s.wave_idle_pending=false;set_root_pc(s,0x1c)?;}
            if pending{
                let completed=s.wave_stage.clone();returns.push(json!({"stage":completed,"normal_return":true,"clock_ms":s.api.engine_ms,"end":goal}));s.semantic_pending=false;
                match completed.as_str(){
                    "config260"=>{start(s,"config262",0xb0,&[0])?;continue;},
                    "config262"=>{start(s,"drawbg",0xc0,&[1,300,2,0,0,0x3f000])?;continue;},
                    "drawbg"|"stop"=>s.wave_stage="ready_bg".into(),
                    "wave"|"restart"|"resume"|"fade"=>s.wave_stage="ready_wave".into(),
                    "pause"=>s.wave_stage="paused".into(),_=>return Err("unknown completed wave job".into()),
                }
            }break;
        }
        if r.stop_reason==VmStopReason::SwitchedThread{continue;}
        if !matches!(r.stop_reason,VmStopReason::Yielded|VmStopReason::WaitingForTime|VmStopReason::WaitingForProcedure|VmStopReason::QuantumExhausted|VmStopReason::WatchdogExceeded){return Err(format!("source wave unexpected stop {:?}",r.stop_reason));}break;
    }
    let frames=s.vm.asynchronous_frame_words(&[0x90,0x60,0x5c,0x58,0x54,0x50,0x4c]);
    Ok(json!({"normal_returns":returns,"clock_ms":s.api.engine_ms,"scheduler_elapsed_us":started.elapsed().as_micros()as u64,"program":program_name(&s.vm),"offset":current_offset(&s.vm),"BP_stack_cells":s.vm.stack.len(),"async_frame_words_90_60_5c_58_54_50_4c":frames,
        "task_headers":(0..5).map(|id|json!({"id":id,"header":(0..9).map(|i|u32_at(&s.vm.memory,0x1b44+id*0x1b8+i*4).unwrap_or(0xffffffff)).collect::<Vec<_>>()})).collect::<Vec<_>>(),
        "manager_flags":(0..8).map(|i|u32_at(&s.vm.memory,0x480+i*4).unwrap_or(0xffffffff)).collect::<Vec<_>>(),
        "async_passes":s.vm.asynchronous_pass_reports().iter().map(|r|json!({"program":r.program,"offset":r.offset,"stop":format!("{:?}",r.stop_reason),"thread":format!("{:?}",r.thread)})).collect::<Vec<_>>()}))
}
pub(super) fn service(s:&mut RetainedSession,r:&JsonValue,paths:&SessionPaths)->Result<JsonValue,String>{
    if json_string(r,"session_id")?!=s.id||json_string(r,"source_id")?!="np_a01_a0"||json_string(r,"source_sha")?!=EVENT_SHA256||json_string(r,"framework_sha")?!=FRAMEWORK_SHA256{return Err("wave service source/session pin mismatch".into());}
    let id=json_string(r,"call_id")?;safe_component(id,"call_id")?;if s.semantic_call_ids.iter().any(|v|v==id){return Err("duplicate wave call identity".into());}
    let op=json_string(r,"semantic_operation")?;let mut init=JsonValue::Null;
    if op=="wave_init"{
        if s.semantic_initialized||r["semantic_state66"]!=1{return Err("wave init requires explicit controlled WORD1 fresh session".into());}
        init=initialize(s)?;
        let film=json!({"session_id":s.id,"call_id":"wave_initial_film","event_id":DRAWFILM_EVENT_ID,"source_id":"np_a01_a0","source_sha":EVENT_SHA256,"source_offset":0xcc,"dispatch_offset":0x104,"caller_next_offset":0x108,"framework_sha":FRAMEWORK_SHA256,"framework_export":"_DrawFilm","framework_entry_offset":0x2f40,"slot_or_selector":0x380,"ring_cells_bottom_to_top":[0,0,0,256,0,0,0,0]});
        init["film380"]=run_source_slot(s,&film,paths)?.receipt;finish_source_slot(s)?;
        s.semantic_clock=Some(Instant::now());s.api.engine_ms=0;start(s,"config260",0xa0,&[5,7,0])?;
    }else{
        if s.api.wave.is_none(){return Err("wave service not initialized".into());}
        if op!="wave_poll"&&(s.semantic_pending||s.wave_idle_pending){return Err("cannot replace pending source wave call/scheduler slice".into());}
        match op{
            "wave_poll"=>{},
            "wave_begin"|"wave_restart"=>{if s.wave_stage!="ready_bg"{return Err("WaveBG requires completed DrawBG/STOP".into());}start(s,if op=="wave_begin"{"wave"}else{"restart"},0xd0,&[1,0,0,35,500,-300,0,1])?;},
            "wave_stop"=>{if !["ready_wave","paused"].contains(&s.wave_stage.as_str()){return Err("STOP requires active source ripple".into());}start(s,"stop",0xd0,&[1,0,0,35,500,-300,0,0])?;},
            "wave_pause"|"wave_resume"=>{
                if (op=="wave_pause"&&s.wave_stage!="ready_wave")||(op=="wave_resume"&&s.wave_stage!="paused"){return Err("source manager pause/resume state".into());}
                let messages=if op=="wave_pause"{vec![0x50000001i32]}else{vec![0x50000000,2]};
                let thread=u32_at(&s.vm.memory,0x13b2c+4*0x10+4)?;if thread==0{return Err("RplMngr thread missing".into());}
                for(i,v)in messages.iter().enumerate(){put_u32(&mut s.vm.memory,0x3f020+i*4,*v as u32)?;}
                s.vm.stack.extend([Value::Int(thread as i32),Value::Int(messages.len()as i32),Value::Ptr(0x3f020)]);
                set_root_pc(s,0xe0)?;s.wave_stage=if op=="wave_pause"{"pause"}else{"resume"}.into();s.semantic_pending=true;
            },
            "wave_fade"=>{if s.wave_stage!="ready_wave"{return Err("film fade requires running ripple".into());}start(s,"fade",0x50,&[1,1000])?;},
            _=>return Err("unknown managed wave operation".into()),
        }
    }
    let detail=tick(s)?;s.semantic_call_ids.push(id.into());
    Ok(json!({"schema":"np.source-wave-service/1","ok":1,"status":if s.semantic_pending||s.wave_idle_pending{"pending"}else{"completed"},"session_id":s.id,"backend_session_id":s.vm_id,"backend_vm_id":s.vm_id,"vm_call_id":id,"operation":op,"stage":s.wave_stage,"initialization":init,"detail":detail,"state":state(s),"wave":s.api.wave.as_ref().map(|w|w.snapshot_without_frame()),"source_calls_completed":s.calls_completed,"source_model_only":true,"original_bgi_runtime_observed":false}))
}
pub(super) fn presentation(s:&RetainedSession,mut response:JsonValue,paths:&SessionPaths,id:&str)->Result<(JsonValue,Option<JsonValue>),String>{
    let started=Instant::now();
    let Some(pixels)=s.api.wave.as_ref().unwrap().render(1280,720).map_err(|e|e.to_string())?else{return Ok((response,None));};
    let rgb=pixels.chunks_exact(4).flat_map(|p|[p[2],p[1],p[0]]).collect::<Vec<_>>();
    let mut png=Vec::new();{
        let mut encoder=png::Encoder::new(&mut png,1280,720);encoder.set_color(png::ColorType::Rgb);encoder.set_depth(png::BitDepth::Eight);encoder.set_compression(png::Compression::Fastest);
        encoder.write_header().map_err(|e|e.to_string())?.write_image_data(&rgb).map_err(|e|e.to_string())?;
    }
    let path=paths.root.join("frames").join(format!("{id}.png"));let digest=sha256(&png);
    response["presentation"]=json!({"path":path,"width":1280,"height":720,"png_sha256":digest,"native_bgrx_sha256":sha256(&pixels),"rgb_sha256":sha256(&rgb),"raster_encode_elapsed_us":started.elapsed().as_micros()as u64,"alpha_policy":"native format1 X byte ignored by opaque background surface"});
    response["wave"]["frame"]=json!({"rendered":true,"size":[1280,720],"native_bgra_sha256":sha256(&pixels)});
    const HEX:&[u8;16]=b"0123456789abcdef";let mut hex=String::with_capacity(png.len()*2);
    for byte in &png{hex.push(HEX[(byte>>4)as usize]as char);hex.push(HEX[(byte&15)as usize]as char);}
    Ok((response,Some(json!({"path":path,"png_hex":hex,"png_sha256":digest}))))
}
