//! S2906 bounded source services. Original BP bodies retain the state authority.
//! The initial probe uses an explicitly declared cooperative clock, not an
//! original game process or a native visual-equivalence oracle.
use super::*;

pub(super) fn add_root_block(vm: &mut Vm, root: usize, instructions: Vec<BpInstruction>) {
    let program = &mut vm.programs[root];
    let code = Arc::make_mut(&mut program.instructions);
    let labels = Arc::make_mut(&mut program.labels);
    for inst in instructions {
        labels.insert(inst.offset as u32,code.len()); code.push(inst);
    }
    program.module_size = 0x100;
}
pub(super) fn dispatch_block(offset: u64, slot: u32) -> Vec<BpInstruction> {
    let address = SLOT_TABLE as u32 + slot*4;
    let mut raw=vec![0x02];raw.extend(address.to_le_bytes());
    vec![instruction(offset,0x02,"push_dword",raw,vec![BpOperand::U32(address)]),
        instruction(offset+5,0x08,"load",vec![0x08,2],vec![BpOperand::U8(2)]),
        instruction(offset+7,0x16,"call",vec![0x16],vec![]),
        instruction(offset+8,0x17,"ret",vec![0x17],vec![])]
}
pub(super) fn set_root_pc(s: &mut RetainedSession, offset: u32) -> Result<(),String> {
    s.vm.current_program=s.root_index;
    s.vm.pc=*s.vm.programs[s.root_index].labels.get(&offset).ok_or("source service root label absent")?;
    Ok(())
}
fn run_to(s: &mut RetainedSession, end: u32, max_steps: usize, clock_on_yield: bool) -> Result<JsonValue,String> {
    let options=VmRunOptions{max_steps:1,trace:false,fail_on_stub:true,collect_diagnostics:true};
    let mut yields=0;let mut steps=0;let mut last=String::new();
    while steps<max_steps {
        if s.vm.current_program==s.root_index && current_offset(&s.vm)==Some(end) && s.vm.call_stack.is_empty() {
            return Ok(json!({"normal_return":true,"steps":steps,"yields":yields,"last":last}));
        }
        let report=s.vm.run_loaded(&mut s.api,&options);steps+=report.steps;
        last=format!("{:?} {}@{:?} depth={} stubs={:?}",report.stop_reason,report.program,report.offset,s.vm.call_stack.len(),report.stubs);
        if report.stop_reason==VmStopReason::Yielded {
            yields+=1;if clock_on_yield { s.vm.advance_time_ms(16); }
        } else if report.stop_reason!=VmStopReason::WatchdogExceeded && report.stop_reason!=VmStopReason::QuantumExhausted {
            return Err(format!("source service stopped: {last}"));
        }
    }
    Err(format!("source service bounded step limit: {last}; yields={yields}; async={:?}",s.vm.asynchronous_pass_reports().iter().map(|r|format!("{}@{:?} {:?} {:?}",r.program,r.offset,r.stop_reason,r.thread)).collect::<Vec<_>>()))
}
pub(super) fn initialize_program(s: &mut RetainedSession,p: BpProgram) -> Result<JsonValue,String> {
    s.vm.stack.push(Value::Program(Arc::new(p)));set_root_pc(s,0x70)?;
    let result=run_to(s,0x71,100000,false)?;set_root_pc(s,0x1c)?;Ok(result)
}
fn run_cooperative_to(s:&mut RetainedSession,end:u32)->Result<JsonValue,String>{
    // Source coroutines must receive a whole scheduler slice, rather than one
    // instruction per root instruction. In particular mtnmngr's 250Hz catch-up
    // loop must not be outrun by an artificial16ms clock on each root yield.
    let options=VmRunOptions{max_steps:0x100000,trace:false,fail_on_stub:true,collect_diagnostics:true};
    let mut passes=0;let mut steps=0;
    while passes<256 {
        let report=s.vm.run_loaded(&mut s.api,&options);passes+=1;steps+=report.steps;
        if let Some(error)=s.api.wave.as_ref().and_then(|w|w.pending_error.as_ref()){return Err(format!("source graph procedure failed: {error}"));}
        if s.vm.current_program==s.root_index && current_offset(&s.vm)==Some(end) && s.vm.call_stack.is_empty(){
            return Ok(json!({"normal_return":true,"passes":passes,"steps":steps,"end":end}));
        }
        if report.stop_reason==VmStopReason::Yielded || report.stop_reason==VmStopReason::WaitingForProcedure || report.stop_reason==VmStopReason::WaitingForTime {
            s.vm.advance_time_ms(16);
            s.api.engine_ms+=16;
        }else if report.stop_reason==VmStopReason::SwitchedThread{
            // Sys80:5E requests the chosen BP thread immediately (native
            //469630 returns3); it is not a time advance or message ack.
            continue;
        }else if report.stop_reason!=VmStopReason::QuantumExhausted && report.stop_reason!=VmStopReason::WatchdogExceeded{
            return Err(format!("cooperative source stopped: {:?} {}@{:?} {:?}",report.stop_reason,report.program,report.offset,report.recent_trace));
        }
    }
    Err(format!("cooperative pass bound; program={} offset={:?}",program_name(&s.vm),current_offset(&s.vm)))
}
pub(super) fn state(s: &RetainedSession) -> JsonValue {
    let row=0x1b44+0x44*0x1b8;
    let words=|start:usize,n:usize|->Vec<u32>{(0..n).map(|i|u32_at(&s.vm.memory,start+i*4).unwrap_or(0xffffffff)).collect()};
    json!({"source_byte66":s.vm.memory.get(0x66).copied(),"source_word66":u16::from_le_bytes([s.vm.memory[0x66],s.vm.memory[0x67]]),
        "ring_depth":u32_at(&s.vm.memory,RING_DEPTH).ok(),"ring_cells":words(RING_CELL0,4),
        "film_handle":u32_at(&s.vm.memory,0x13e3c).ok(),"film_cache_b0e0":words(0x169d0+0xb0e0,4),
        "task44_header":words(row,9),"task44_tail":words(row+0x128,8),
        "filters":s.api.filters.values().map(|o|json!({"handle":o.handle as u32,"position24_28":o.position24_28,"strength9c":o.strength9c,"overrideA0":o.override_a0,"transformA4":o.transform_a4,"display_state":o.display_state_value})).collect::<Vec<_>>(),
        "render_dirty":s.api.render_dirty,"graph_trace":s.api.graph_trace,"source_program_loads":s.api.program_load_trace})
}
fn load_programs(s: &mut RetainedSession) -> Result<Vec<JsonValue>,String> {
    let names=["scrsys","scrgrp3","mtnmngr","mtnmngrslm","mtnmngrslmx","mtnmngrbcm","mtnmngrsf","mtnmngrsfo","mtnmngrflc","mtnmngrflcf","mtnmngrscs","mtnmngrmc"];
    let expected:JsonValue=serde_json::from_str(include_str!("../../source-program-pins-r01.json")).map_err(|e|e.to_string())?;
    let mut pins=Vec::new();
    for name in names {
        let path=PathBuf::from(ROOT).join("工程/涅布＊普拉斯/解包/sysprg.arc").join(format!("{name}._bp"));
        let raw=fs::read(&path).map_err(|e|format!("read declared source {name}: {e}"))?;
        if expected[name].as_str()!=Some(sha256(&raw).as_str()){return Err(format!("declared source program pin mismatch: {name}"));}
        let key=format!("sysprg.arc:{name}._bp");
        let program=parse_bp_program(Some(key.clone()),&raw);
        pins.push(json!({"name":name,"path":path,"sha256":sha256(&raw),"bytes":raw.len()}));
        s.api.source_programs.insert(key,program);
    }
    Ok(pins)
}
pub(super) fn prepare_services(s:&mut RetainedSession,state66:u8)->Result<JsonValue,String>{
    if s.semantic_initialized{return Err("semantic initialization cannot replace live shared state".into());}
    add_root_block(&mut s.vm,s.root_index,vec![
        instruction(0x70,0x16,"call",vec![0x16],vec![]),instruction(0x71,0x17,"ret",vec![0x17],vec![]),
        instruction(0x80,0x80,"sys1",vec![0x80,0x5f],vec![BpOperand::U8(0x5f)]),instruction(0x81,0x17,"ret",vec![0x17],vec![]),
        instruction(0x90,0x80,"sys1",vec![0x80,0x44],vec![BpOperand::U8(0x44)]),instruction(0x91,0x17,"ret",vec![0x17],vec![])]);
    add_root_block(&mut s.vm,s.root_index,dispatch_block(0x40,0x129));
    let mut fade=dispatch_block(0x50,0x388);fade.pop();
    fade.push(instruction(0x58,0x80,"sys1",vec![0x80,0x5f],vec![BpOperand::U8(0x5f)]));
    fade.push(instruction(0x5a,0x17,"ret",vec![0x17],vec![]));add_root_block(&mut s.vm,s.root_index,fade);
    let pins=load_programs(s)?;let mut inits=Vec::new();
    for name in ["scrsys","scrgrp3"] {
        let p=s.api.source_programs.get(&format!("sysprg.arc:{name}._bp")).unwrap().clone();
        inits.push(json!({"program":name,"run":initialize_program(s,p)?}));
    }
    // This value is an explicit controlled host-bootstrap input. It is not
    // inferred from zero-filled allocation or promoted to native startup fact.
    s.vm.memory[0x66..0x68].copy_from_slice(&(state66 as u16).to_le_bytes());
    s.vm.stack.extend([Value::Str("sysprg.arc".into()),Value::Str("mtnmngr._bp".into()),Value::Int(0x400),Value::Int(0x4000),Value::Int(0x8000)]);
    set_root_pc(s,0x90)?;run_to(s,0x91,20000,false)?;
    let options=VmRunOptions{max_steps:0x100000,trace:false,fail_on_stub:true,collect_diagnostics:true};
    set_root_pc(s,0x80)?;let report=s.vm.run_loaded(&mut s.api,&options);
    if report.stop_reason.is_fatal(){return Err(format!("source motion initialization failed: {:?}",report.recent_trace));}
    set_root_pc(s,0x1c)?;s.semantic_initialized=true;
    Ok(json!({"source_pins":pins,"initializations":inits,"byte66":state66,"byte67":0,"word66":state66 as u16,"state66_origin":"explicit_controlled_host_bootstrap_not_original_startup","state":state(s)}))
}
pub(super) fn service(s:&mut RetainedSession,request:&JsonValue,paths:&SessionPaths)->Result<JsonValue,String>{
    if json_string(request,"session_id")?!=s.id{return Err("semantic session mismatch".into());}
    let call_id=json_string(request,"call_id")?;safe_component(call_id,"call_id")?;
    if s.semantic_call_ids.iter().any(|v|v==call_id){return Err("duplicate semantic call identity".into());}
    if json_string(request,"source_id")?!="np_a01_a0" || json_string(request,"source_sha")?!=EVENT_SHA256
        || json_string(request,"framework_sha")?!=FRAMEWORK_SHA256{return Err("semantic request source pin mismatch".into());}
    let op=json_string(request,"semantic_operation")?;let mut detail=json!({});
    if op=="drawfilm" {
        if s.semantic_initialized || s.semantic_pending{return Err("drawfilm initial producer cannot be replayed".into());}
        let (_,slot,_,_)=validate_request(request,&s.id)?;
        if slot!=0x380{return Err("semantic DrawFilm requires source380 producer".into());}
        let state66=request.get("semantic_state66").and_then(JsonValue::as_u64).filter(|v|*v<=255).ok_or("NP_SOURCE_BYTE66_UNINITIALIZED: explicit host state required")?;
        detail["initialization"]=prepare_services(s,state66 as u8)?;
        let output=run_source_slot(s,request,paths)?;
        detail["actual_source_call"]=output.receipt;finish_source_slot(s)?;
    } else {
        if !s.semantic_initialized{return Err("NP_SEMANTIC_SESSION_NOT_INITIALIZED".into());}
        if op=="sys129" {
            if s.semantic_pending || current_offset(&s.vm)!=Some(0x1c) || !s.vm.call_stack.is_empty()
                || json_string(request,"framework_export")?!="_WaveBG" || request["dispatch_offset"].as_u64()!=Some(0xc3d4)
                || request["slot_or_selector"].as_u64()!=Some(0x129) || request["source_offset"].as_u64()!=Some(0x1a4)
                || request["caller_next_offset"].as_u64()!=Some(0x204) || request["framework_entry_offset"].as_u64()!=Some(0xc118)
                || json_string(request,"event_id")?!="np_a01_a0_0001A4_wavebg" || request["ring_cells_bottom_to_top"]!=json!([]){return Err("sys129 source/control binding mismatch".into());}
            if u32_at(&s.vm.memory,RING_DEPTH)?!=0{return Err("sys129 caller result ring was not empty".into());}
            set_root_pc(s,0x40)?;detail["run"]=run_to(s,0x48,10000,false)?;
            let count=u32_at(&s.vm.memory,RING_DEPTH)?;
            if count!=1{return Err(format!("sys129 produced unexpected result depth{count}"));}
            detail["result_cells"]=json!([u32_at(&s.vm.memory,RING_CELL0)?]);
            // The outer BCS bridge consumes exactly the produced ring cell.
            put_u32(&mut s.vm.memory,RING_DEPTH,0)?;finish_source_slot(s)?;
        }else if op=="fade388" || op=="poll388" {
            if json_string(request,"framework_export")?!="_FadeFilm" || request["dispatch_offset"].as_u64()!=Some(0x6e10)
                || request["slot_or_selector"].as_u64()!=Some(0x388) || request["source_offset"].as_u64()!=Some(0x220)
                || request["caller_next_offset"].as_u64()!=Some(0x234) || request["framework_entry_offset"].as_u64()!=Some(0x6dbc)
                || json_string(request,"event_id")?!="np_a01_a0_000220_fadefilm"{return Err("fade388 source binding mismatch".into());}
            if op=="fade388" {
                if s.semantic_pending || current_offset(&s.vm)!=Some(0x1c) || !s.vm.call_stack.is_empty() || u32_at(&s.vm.memory,RING_DEPTH)?!=0{return Err("fade388 requires idle retained source continuation".into());}
                if request["ring_cells_bottom_to_top"]!=json!([1,1000]){return Err("fade388 cells differ from pinned BCS consumer".into());}
                put_u32(&mut s.vm.memory,RING_DEPTH,2)?;put_u32(&mut s.vm.memory,RING_CELL0,1)?;put_u32(&mut s.vm.memory,RING_CELL0+4,1000)?;
                set_root_pc(s,0x50)?;s.semantic_pending=true;s.semantic_clock=Some(Instant::now());
            }else if !s.semantic_pending{return Err("poll388 has no pending source call".into());}
            let elapsed=s.semantic_clock.ok_or("semantic clock absent")?.elapsed().as_millis() as u64;
            let delta=elapsed.saturating_sub(s.api.engine_ms);s.api.engine_ms=elapsed;s.vm.advance_time_ms(delta);
            let options=VmRunOptions{max_steps:0x100000,trace:false,fail_on_stub:true,collect_diagnostics:true};
            let report=s.vm.run_loaded(&mut s.api,&options);
            if report.stop_reason.is_fatal(){return Err(format!("source388 failed: {}@{:?} {:?}",report.program,report.offset,report.recent_trace));}
            let done=s.vm.current_program==s.root_index && current_offset(&s.vm)==Some(0x5a) && s.vm.call_stack.is_empty();
            detail=json!({"normal_return":done,"stop_reason":format!("{:?}",report.stop_reason),"program":report.program,"offset":report.offset,"elapsed_ms":elapsed,
                "recent_source_trace":report.recent_trace,"BP_stack_after":values_summary(&s.vm.stack),"BCS_result_ring_depth":u32_at(&s.vm.memory,RING_DEPTH)?});
            if done {
                if u32_at(&s.vm.memory,RING_DEPTH)?!=0 || u32_at(&s.vm.memory,0x13e3c)?!=0 || !s.api.filters.is_empty(){return Err("source388 returned without clearing ring/film state".into());}
                s.semantic_pending=false;finish_source_slot(s)?;
            }
        }else{return Err("unknown semantic service operation".into());}
    }
    s.semantic_call_ids.push(call_id.to_string());
    Ok(json!({"schema":"np.source-semantic-service/1","ok":1,"status":if s.semantic_pending{"pending"}else{"completed"},
        "session_id":s.id,"backend_session_id":s.vm_id,"backend_vm_id":s.vm_id,"vm_call_id":call_id,
        "operation":op,"source_model_only":true,"original_bgi_runtime_observed":false,"detail":detail,"state":state(s)}))
}
pub(super) fn probe(args: &[String]) -> Result<(),String> {
    let out=PathBuf::from(arg_value(args,"--out")?);
    if !out.is_dir(){return Err("semantic probe evidence directory must be pre-created by the owning Python host".into());}
    let paths=session_paths(out.clone());let pin=PathBuf::from(arg_value(args,"--input-pin")?);
    let initialized=init_retained_session(&paths,"s2906-semantics",&pin,&arg_value(args,"--input-pin-sha256")?)?;
    let mut s=initialized.session;
    add_root_block(&mut s.vm,s.root_index,vec![
        instruction(0x70,0x16,"call",vec![0x16],vec![]),instruction(0x71,0x17,"ret",vec![0x17],vec![]),
        instruction(0x80,0x80,"sys1",vec![0x80,0x5f],vec![BpOperand::U8(0x5f)]),instruction(0x81,0x17,"ret",vec![0x17],vec![]),
        instruction(0x90,0x80,"sys1",vec![0x80,0x44],vec![BpOperand::U8(0x44)]),instruction(0x91,0x17,"ret",vec![0x17],vec![])]);
    for (offset,slot) in [(0x40,0x129),(0x50,0x388)] {
        let mut block=dispatch_block(offset,slot);
        if slot==0x388 {
            block.pop();block.push(instruction(0x58,0x80,"sys1",vec![0x80,0x5f],vec![BpOperand::U8(0x5f)]));
            block.push(instruction(0x5a,0x17,"ret",vec![0x17],vec![]));
        }
        add_root_block(&mut s.vm,s.root_index,block);
    }
    let pins=load_programs(&mut s)?;let mut observations=Vec::new();
    for name in ["scrsys","scrgrp3"] {
        let p=s.api.source_programs.get(&format!("sysprg.arc:{name}._bp")).unwrap().clone();
        observations.push(json!({"init":name,"result":initialize_program(&mut s,p)?}));
    }
    // Three discriminating byte states execute the exact registered sys129 body
    // and its real 14EF0 producer. This is a controlled state test only.
    for value in [0u8,1,255] {
        s.vm.memory[0x66]=value;set_root_pc(&mut s,0x40)?;
        let result=run_to(&mut s,0x48,10000,false)?;
        let depth=u32_at(&s.vm.memory,RING_DEPTH)?;let cell=u32_at(&s.vm.memory,RING_CELL0)?;
        observations.push(json!({"sys129_byte":value,"result":result,"return_depth":depth,"return_cell":cell,"matches":depth==1 && cell==value as u32}));
        put_u32(&mut s.vm.memory,RING_DEPTH,0)?;set_root_pc(&mut s,0x1c)?;
    }
    s.vm.memory[0x66]=0;
    // Launch the real motion manager with the exact scrdrv@10D8..10E9 args.
    s.vm.stack.extend([Value::Str("sysprg.arc".into()),Value::Str("mtnmngr._bp".into()),Value::Int(0x400),Value::Int(0x4000),Value::Int(0x8000)]);
    set_root_pc(&mut s,0x90)?;let launch=run_to(&mut s,0x91,20000,false);
    observations.push(json!({"motion_manager_launch":launch,"state":state(&s)}));
    let mut motion_failure=None;
    if launch.is_ok() {
        let options=VmRunOptions{max_steps:64,trace:false,fail_on_stub:true,collect_diagnostics:true};
        for _ in 0..64 {
            set_root_pc(&mut s,0x80)?;let report=s.vm.run_loaded(&mut s.api,&options);
            if report.stop_reason.is_fatal(){motion_failure=Some(format!("{:?} {}@{:?} {:?}",report.stop_reason,report.program,report.offset,report.recent_trace));break;}
        }
        observations.push(json!({"motion_manager_initialization_failure":motion_failure,"state":state(&s)}));
    }
    set_root_pc(&mut s,0x1c)?;
    let request=json!({"session_id":s.id,"call_id":"film380-real-source-state","event_id":"np_a01_a0_0000CC_drawfilm","source_id":"np_a01_a0","source_sha":EVENT_SHA256,
        "source_offset":0xcc,"dispatch_offset":0x104,"caller_next_offset":0x108,"framework_sha":FRAMEWORK_SHA256,"framework_export":"_DrawFilm","framework_entry_offset":0x2f40,
        "slot_or_selector":0x380,"ring_cells_bottom_to_top":[0,0,0,256,0,0,0,0]});
    let draw=run_source_slot(&mut s,&request,&paths).map(|v|v.response);
    observations.push(json!({"drawfilm380":draw,"state":state(&s)}));
    let mut fade=Err("380 or motion manager did not complete".to_string());
    if draw.is_ok() && motion_failure.is_none() {
        put_u32(&mut s.vm.memory,RING_DEPTH,2)?;put_u32(&mut s.vm.memory,RING_CELL0,1)?;put_u32(&mut s.vm.memory,RING_CELL0+4,1000)?;
        set_root_pc(&mut s,0x50)?;fade=run_cooperative_to(&mut s,0x5a);
        observations.push(json!({"fadefilm388":fade,"state":state(&s)}));
    }
    let result=json!({"schema":"np.source-semantics-probe/1","source_pins":pins,"observations":observations,
        "fade_completed":fade.is_ok(),"clock_policy":"probe advances16ms only on real BP cooperative yield; no original runtime claim",
        "original_np_exe_launched":false,"source_control":"portable BP; no TJS/BCS wrapper return asserted"});
    // Match the established transport boundary: Rust is a read-only service;
    // the owning Python host persists every result artifact.
    println!("{}",json_text(&result)?);
    Ok(())
}

/// Diagnostic source-order consumer. Unknown graph effects retain their real
/// stop, and no BP cache/object is seeded by this caller.
pub(super) fn wave_probe(args:&[String])->Result<(),String>{
    let out=PathBuf::from(arg_value(args,"--out")?);
    if !out.is_dir(){return Err("wave probe output must be pre-created".into());}
    let paths=session_paths(out);let pin=PathBuf::from(arg_value(args,"--input-pin")?);
    let mut s=init_retained_session(&paths,"s2906-wave-working",&pin,&arg_value(args,"--input-pin-sha256")?)?.session;
    let setup=prepare_services(&mut s,1)?;
    let resource_pins:JsonValue=serde_json::from_str(include_str!("../../source-wave-resource-pins-r03.json")).map_err(|e|e.to_string())?;
    let bg_archive=PathBuf::from(json_string(&resource_pins["data02400.arc"],"path")?);
    if fs::metadata(&bg_archive).map_err(|e|e.to_string())?.len()!=json_u64(&resource_pins["data02400.arc"],"bytes")?
        || sha256_file(&bg_archive)?!=json_string(&resource_pins["data02400.arc"],"sha256")?{return Err("source image archive pin mismatch".into());}
    let resources=ResourceManager::from_authorized_files(PathBuf::from(GAME_ROOT),vec![(bg_archive.clone(),File::open(bg_archive).map_err(|e|e.to_string())?)])
        .map_err(|e|e.to_string())?;
    if !resources.register_composite_archive("data02xxx.arc",vec!["data02400.arc".into()]){return Err("source composite registration failed".into());}
    s.api.source_resources=Some(resources);
    s.api.wave=Some(wave_graph::WaveGraph::default());
    let extra_pins:JsonValue=serde_json::from_str(include_str!("../../source-wave-program-pins-r03.json")).map_err(|e|e.to_string())?;
    for name in ["scrgrp2","rplctrl","rplmngr"]{
        let path=PathBuf::from(ROOT).join("工程/涅布＊普拉斯/解包/sysprg.arc").join(format!("{name}._bp"));
        let raw=fs::read(path).map_err(|e|e.to_string())?;
        if extra_pins[name]["sha256"].as_str()!=Some(sha256(&raw).as_str()) || extra_pins[name]["bytes"].as_u64()!=Some(raw.len()as u64){return Err(format!("wave BP pin mismatch {name}"));}
        let key=format!("sysprg.arc:{name}._bp");s.api.source_programs.insert(key.clone(),parse_bp_program(Some(key),&raw));
    }
    let grp2=s.api.source_programs["sysprg.arc:scrgrp2._bp"].clone();
    let grp2_init=initialize_program(&mut s,grp2)?;
    // Exact original scrdrv file10EB..10FC async-launch contract.
    s.vm.stack.extend([Value::Str("sysprg.arc".into()),Value::Str("rplmngr._bp".into()),Value::Int(0x400),Value::Int(0x4000),Value::Int(0x8000)]);
    set_root_pc(&mut s,0x90)?;let rpl_launch=run_to(&mut s,0x91,20000,false)?;
    set_root_pc(&mut s,0x80)?;
    let manager_init=s.vm.run_loaded(&mut s.api,&VmRunOptions{max_steps:0x100000,trace:false,fail_on_stub:true,collect_diagnostics:true});
    if manager_init.stop_reason.is_fatal(){return Err(format!("RplMngr initialization failed {:?}",manager_init.recent_trace));}
    set_root_pc(&mut s,0x1c)?;
    let request=json!({"session_id":s.id,"call_id":"source-film-first","event_id":DRAWFILM_EVENT_ID,
        "source_id":"np_a01_a0","source_sha":EVENT_SHA256,"source_offset":0xcc,"dispatch_offset":0x104,
        "caller_next_offset":0x108,"framework_sha":FRAMEWORK_SHA256,"framework_export":"_DrawFilm",
        "framework_entry_offset":0x2f40,"slot_or_selector":0x380,"ring_cells_bottom_to_top":[0,0,0,256,0,0,0,0]});
    let film=run_source_slot(&mut s,&request,&paths)?.receipt;finish_source_slot(&mut s)?;
    for (offset,slot) in [(0xa0,0x260),(0xb0,0x262),(0xc0,0x242),(0xd0,0x24e)]{
        let mut block=dispatch_block(offset,slot);block.pop();
        block.push(instruction(offset+8,0x80,"sys1",vec![0x80,0x5f],vec![BpOperand::U8(0x5f)]));
        block.push(instruction(offset+10,0x17,"ret",vec![0x17],vec![]));
        add_root_block(&mut s.vm,s.root_index,block);
    }
    // Typed string marshalling reserves only this caller-owned ASCII span.
    // It does not claim any original BGI heap address or seed a graphic cache.
    let text_address=0x3f000usize;
    s.vm.memory[text_address..text_address+6].copy_from_slice(b"EF05A\0");
    let mut observations=Vec::new();
    let calls=[(0xa0,0x260,vec![5i32,7,0]),(0xb0,0x262,vec![0]),
        (0xc0,0x242,vec![1,300,2,0,0,text_address as i32]),
        (0xd0,0x24e,vec![1,0,0,35,500,-300,0,1])];
    for (offset,slot,cells) in calls{
        put_u32(&mut s.vm.memory,RING_DEPTH,cells.len()as u32)?;
        for(i,value)in cells.iter().enumerate(){put_u32(&mut s.vm.memory,RING_CELL0+i*4,*value as u32)?;}
        set_root_pc(&mut s,offset)?;let result=run_cooperative_to(&mut s,offset+10);
        observations.push(json!({"slot":slot,"caller_cells":cells,"result":result,"state":state(&s),
            "cache_bg":(0..16).map(|i|u32_at(&s.vm.memory,0x2155c+i*4).unwrap_or(0xffffffff)).collect::<Vec<_>>(),
            "config":(0..3).map(|i|u32_at(&s.vm.memory,0x21ec4+i*4).unwrap_or(0xffffffff)).collect::<Vec<_>>(),
            "BP_stack":values_summary(&s.vm.stack),"BP_program":program_name(&s.vm),"BP_offset":current_offset(&s.vm),"wave":s.api.wave.as_ref().map(|w|w.snapshot())}));
        if result.is_err(){break;}
        finish_source_slot(&mut s)?;
    }
    let mut lifecycle=Vec::new();
    if observations.len()==4 && observations.last().is_some_and(|r|r["result"]["Ok"].is_object()){
        add_root_block(&mut s.vm,s.root_index,vec![
            instruction(0xe0,0x80,"sys1",vec![0x80,0x4a],vec![BpOperand::U8(0x4a)]),
            instruction(0xe2,0x80,"sys1",vec![0x80,0x5f],vec![BpOperand::U8(0x5f)]),
            instruction(0xe4,0x17,"ret",vec![0x17],vec![])]);
        let thread=u32_at(&s.vm.memory,0x13b2c+4*0x10+4)?;
        if thread==0{return Err("source RplMngr task4 thread absent".into());}
        for (name,delta,messages) in [
            ("advance16",16,vec![]),("advance32",16,vec![]),
            ("pause",0,vec![0x50000001i32]),("paused160",160,vec![]),
            ("resume_speed2",0,vec![0x50000000,2]),("speed2_16",16,vec![]),("speed2_32",16,vec![])]{
            if delta>0{s.vm.advance_time_ms(delta);s.api.engine_ms+=delta;}
            if messages.is_empty(){set_root_pc(&mut s,0x80)?;}
            else{
                for (i,value)in messages.iter().enumerate(){put_u32(&mut s.vm.memory,0x3f020+i*4,*value as u32)?;}
                s.vm.stack.extend([Value::Int(thread as i32),Value::Int(messages.len()as i32),Value::Ptr(0x3f020)]);
                set_root_pc(&mut s,0xe0)?;
            }
            let result=if messages.is_empty(){run_cooperative_to(&mut s,0x81)}else{run_cooperative_to(&mut s,0xe4)};
            lifecycle.push(json!({"name":name,"thread":thread,"delta_ms":delta,"messages":messages,"result":result,"wave":s.api.wave.as_ref().map(|w|w.snapshot())}));
            if result.is_err(){break;}set_root_pc(&mut s,0x1c)?;
        }
        for (name,cells)in [("source_stop_wave",vec![1i32,0,0,35,500,-300,0,0]),("source_restart_wave",vec![1,0,0,35,500,-300,0,1])]{
            put_u32(&mut s.vm.memory,RING_DEPTH,cells.len()as u32)?;for(i,v)in cells.iter().enumerate(){put_u32(&mut s.vm.memory,RING_CELL0+i*4,*v as u32)?;}
            set_root_pc(&mut s,0xd0)?;let result=run_cooperative_to(&mut s,0xda);
            lifecycle.push(json!({"name":name,"result":result,"wave":s.api.wave.as_ref().map(|w|w.snapshot()),
                "cache_bg":(0..16).map(|i|u32_at(&s.vm.memory,0x2155c+i*4).unwrap_or(0xffffffff)).collect::<Vec<_>>()}));
            if result.is_err(){break;}finish_source_slot(&mut s)?;
        }
        if lifecycle.last().is_some_and(|r|r["result"]["Ok"].is_object()){
            put_u32(&mut s.vm.memory,RING_DEPTH,2)?;put_u32(&mut s.vm.memory,RING_CELL0,1)?;put_u32(&mut s.vm.memory,RING_CELL0+4,1000)?;
            set_root_pc(&mut s,0x50)?;let result=run_cooperative_to(&mut s,0x5a);
            lifecycle.push(json!({"name":"source_fade388_with_ripple_running","result":result,"film_state":state(&s),"wave":s.api.wave.as_ref().map(|w|w.snapshot())}));
        }
    }
    println!("{}",json_text(&json!({"schema":"np.source-wave-working-probe/1","setup":setup,"extra_pins":extra_pins,"resource_pins":resource_pins,"scrgrp2_init":grp2_init,"rpl_launch":rpl_launch,"film":film,
        "observations":observations,"lifecycle":lifecycle,"source_order":"film380 -> controlled config260[5,7,0] -> z262[0] -> actual242 ->24E ->pause/resume ->stop/restart ->film388",
        "word66_origin":"explicit source-default WORD1 subset; other startup state unproven",
        "original_np_exe_launched":false,"production_pass":false}))?);
    Ok(())
}
