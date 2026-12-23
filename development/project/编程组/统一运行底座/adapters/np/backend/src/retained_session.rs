use super::*;
use std::io::{BufRead, BufReader, Write};
use std::thread;
use std::time::{Duration, Instant};
mod semantic_calls;
mod wave_services;
pub(super) fn semantics_probe(args: &[String]) -> Result<(), String> { semantic_calls::probe(args) }
pub(super) fn wave_probe(args: &[String]) -> Result<(), String> { semantic_calls::wave_probe(args) }

const SCRSLCT2: &str = "sysprg.arc:scrslct2._bp";
const SCRSLCT2_BYTES: usize = 26_528;
const SCRSLCT2_SHA256: &str = "41b9f1600874ddc77f6eae845339857e6f207d1beab82bbf703327fe2c1f3a4f";
const MAX_BOOT_STEPS: usize = 200_000;
const MAX_CALL_STEPS: usize = 200_000;
const POLL_MS: u64 = 15;

#[derive(Clone)]
struct SessionPaths {
    root: PathBuf,
    requests: PathBuf,
    responses: PathBuf,
    bootstrap_receipt: PathBuf,
}

struct RetainedSession {
    id: String,
    vm_id: String,
    vm: Vm,
    api: CandidateApi,
    root_index: usize,
    bootstrap_receipt_path: String,
    bootstrap_receipt_sha256: String,
    calls_completed: u64,
    semantic_initialized:bool,
    semantic_pending:bool,
    semantic_clock:Option<Instant>,
    semantic_call_ids:Vec<String>,
    wave_stage:String,
    wave_idle_pending:bool,
}

struct InitializedSession {
    session: RetainedSession,
    bootstrap_receipt: JsonValue,
    ready: JsonValue,
}

struct SlotOutput {
    response: JsonValue,
    receipt: JsonValue,
    response_path: PathBuf,
    receipt_path: PathBuf,
    receipt_sha256: String,
}

fn json_bytes(value: &JsonValue) -> Result<Vec<u8>, String> {
    serde_json::to_vec_pretty(value).map_err(|e| format!("serialize JSON: {e}"))
}

fn json_text(value: &JsonValue) -> Result<String, String> {
    String::from_utf8(json_bytes(value)?).map_err(|e| format!("JSON text is not UTF-8: {e}"))
}

fn write_atomic(path: &Path, bytes: &[u8]) -> Result<(), String> {
    let parent = path.parent().ok_or_else(|| format!("no parent for {}", path.display()))?;
    fs::create_dir_all(parent).map_err(|e| format!("create {}: {e}", parent.display()))?;
    let file_name = path.file_name().ok_or_else(|| format!("no file name for {}", path.display()))?.to_string_lossy();
    let temporary = parent.join(format!(".{file_name}.{}.tmp", std::process::id()));
    let mut file = File::create(&temporary).map_err(|e| format!("create {}: {e}", temporary.display()))?;
    file.write_all(bytes).map_err(|e| format!("write {}: {e}", temporary.display()))?;
    file.sync_all().map_err(|e| format!("sync {}: {e}", temporary.display()))?;
    fs::rename(&temporary, path).map_err(|e| format!("rename {} to {}: {e}", temporary.display(), path.display()))
}

fn write_json(path: &Path, value: &JsonValue) -> Result<String, String> {
    let bytes = json_bytes(value)?;
    write_atomic(path, &bytes)?;
    Ok(sha256(&bytes))
}

fn tjs_quote(value: &str) -> Result<String, String> {
    let mut quoted = String::from("'");
    for ch in value.chars() {
        match ch {
            '\\' => quoted.push_str("\\\\"),
            '\'' => quoted.push_str("\\'"),
            '\n' => quoted.push_str("\\n"),
            '\r' => quoted.push_str("\\r"),
            '\t' => quoted.push_str("\\t"),
            ch if ch.is_control() => return Err(format!("unsupported control character in TJS output: U+{:04X}", ch as u32)),
            ch => quoted.push(ch),
        }
    }
    quoted.push('\'');
    Ok(quoted)
}

fn tjs_value(value: &JsonValue) -> Result<String, String> {
    match value {
        JsonValue::Null => Ok("void".into()),
        JsonValue::Bool(value) => Ok(if *value { "true" } else { "false" }.into()),
        JsonValue::Number(value) => Ok(value.to_string()),
        JsonValue::String(value) => tjs_quote(value),
        JsonValue::Array(values) => {
            let encoded = values.iter().map(tjs_value).collect::<Result<Vec<_>, _>>()?.join(", ");
            Ok(format!("[{encoded}]"))
        }
        JsonValue::Object(values) => {
            let mut pairs = Vec::with_capacity(values.len());
            for (key, value) in values {
                pairs.push(format!("{} => {}", tjs_quote(key)?, tjs_value(value)?));
            }
            if pairs.is_empty() {
                Ok("%[]".into())
            } else {
                Ok(format!("%[ {} ]", pairs.join(", ")))
            }
        }
    }
}

fn tjs_binding(global_name: &str, value: &JsonValue) -> Result<String, String> {
    let encoded = tjs_value(value)?;
    Ok(format!("global.{global_name} = {encoded};\n"))
}

fn write_tjs(path: &Path, global_name: &str, value: &JsonValue) -> Result<(), String> {
    let text = tjs_binding(global_name, value)?;
    write_atomic(path, text.as_bytes())
}

fn read_json(path: &Path) -> Result<JsonValue, String> {
    let bytes = fs::read(path).map_err(|e| format!("read {}: {e}", path.display()))?;
    serde_json::from_slice(&bytes).map_err(|e| format!("parse {}: {e}", path.display()))
}

fn json_string<'a>(value: &'a JsonValue, key: &str) -> Result<&'a str, String> {
    value.get(key).and_then(JsonValue::as_str).ok_or_else(|| format!("request field {key} must be a string"))
}

fn json_u64(value: &JsonValue, key: &str) -> Result<u64, String> {
    value.get(key).and_then(JsonValue::as_u64).ok_or_else(|| format!("request field {key} must be an unsigned integer"))
}

fn safe_component(value: &str, label: &str) -> Result<(), String> {
    if value.is_empty() || value.len() > 160 || !value.chars().all(|ch| ch.is_ascii_alphanumeric() || matches!(ch, '-' | '_' | '.')) {
        return Err(format!("{label} must contain only ASCII letters, digits, dot, underscore, or hyphen"));
    }
    if value == "." || value == ".." {
        return Err(format!("invalid {label}"));
    }
    Ok(())
}

fn session_paths(root: PathBuf) -> SessionPaths {
    SessionPaths {
        requests: root.join("requests"),
        responses: root.join("responses"),
        bootstrap_receipt: root.join("bootstrap.receipt.json"),
        root,
    }
}

fn parse_offset(value: &str, key: &str) -> Result<u64, String> {
    let parsed = if let Some(hex) = value.strip_prefix("0x").or_else(|| value.strip_prefix("0X")) {
        u64::from_str_radix(hex, 16)
    } else {
        value.parse::<u64>()
    };
    parsed.map_err(|e| format!("invalid {key}={value:?}: {e}"))
}

fn sha256_hex_matches(actual: &str, expected: &str) -> bool {
    actual.eq_ignore_ascii_case(expected)
}

fn validate_bootstrap_member_pins(pin: &JsonValue) -> Result<(), String> {
    const EXPECTED: [(&str, u64, &str); 5] = [
        ("scrdrv._bp", DRIVER_BYTES as u64, DRIVER_SHA256),
        ("scrctrl._bp", SCRCTRL_BYTES as u64, SCRCTRL_SHA256),
        ("scrmsg._bp", SCRMSG_BYTES as u64, SCRMSG_SHA256),
        ("scrslct2._bp", SCRSLCT2_BYTES as u64, SCRSLCT2_SHA256),
        ("scrgrp1._bp", SCRGRP1_BYTES as u64, SCRGRP1_SHA256),
    ];
    let members = pin.pointer("/read_only_inputs/members")
        .and_then(JsonValue::as_array)
        .ok_or("bootstrap pin missing read_only_inputs.members array")?;
    if members.len() != EXPECTED.len() {
        return Err(format!("bootstrap member pin count mismatch: expected {}, got {}", EXPECTED.len(), members.len()));
    }
    for (index, (expected_name, expected_bytes, expected_sha)) in EXPECTED.iter().enumerate() {
        let member = &members[index];
        let name = member.get("name").and_then(JsonValue::as_str)
            .ok_or_else(|| format!("bootstrap member[{index}] name must be a string"))?;
        let bytes = member.get("bytes").and_then(JsonValue::as_u64)
            .ok_or_else(|| format!("bootstrap member[{index}] bytes must be an unsigned integer"))?;
        let sha = member.get("sha256").and_then(JsonValue::as_str)
            .ok_or_else(|| format!("bootstrap member[{index}] sha256 must be a string"))?;
        if name != *expected_name || bytes != *expected_bytes || !sha256_hex_matches(sha, expected_sha) {
            return Err(format!(
                "bootstrap member pin mismatch at index {index}: expected {expected_name}/{expected_bytes}/{expected_sha}, got {name}/{bytes}/{sha}"
            ));
        }
    }
    Ok(())
}

fn validate_bootstrap_pin(path: &Path, expected_sha: &str) -> Result<JsonValue, String> {
    let actual_sha = sha256_file(path)?;
    if !sha256_hex_matches(&actual_sha, expected_sha) {
        return Err(format!("bootstrap pin SHA mismatch: expected {expected_sha}, got {actual_sha}"));
    }
    let pin = read_json(path)?;
    if pin.get("schema").and_then(JsonValue::as_str) != Some("np-retained-backend-bootstrap-input/1")
        || pin.get("claim_class").and_then(JsonValue::as_str) != Some("explicit_host_bootstrap_candidate_not_original_route_equivalence")
        || pin.get("official_core_commit").and_then(JsonValue::as_str) != Some(CORE_COMMIT)
        || pin.get("event_payloads").and_then(JsonValue::as_str).is_none_or(|v| !v.starts_with("none in bootstrap input"))
    {
        return Err("bootstrap input does not match the retained-session bootstrap-only contract".into());
    }
    let inputs = pin.get("read_only_inputs").ok_or("bootstrap pin missing read_only_inputs")?;
    if inputs.pointer("/sysprg_arc/sha256").and_then(JsonValue::as_str) != Some(ARCHIVE_SHA256) {
        return Err("bootstrap sysprg.arc SHA pin mismatch".into());
    }
    validate_bootstrap_member_pins(&pin)?;
    let host = pin.get("host_bootstrap").ok_or("bootstrap pin missing host_bootstrap")?;
    if host.get("api").and_then(JsonValue::as_str) != Some("target-1.539 SysCall 80:70")
        || host.get("exponent").and_then(JsonValue::as_i64) != Some(GLOBAL_EXPONENT as i64)
        || host.get("zeroed_bytes").and_then(JsonValue::as_u64) != Some(GLOBAL_SIZE as u64)
        || host.get("source_init_required_end_exclusive").and_then(JsonValue::as_u64) != Some(GLOBAL_REQUIRED_END as u64)
    {
        return Err("bootstrap host SysCall 80:70 contract does not match the retained VM setup".into());
    }
    let source_init = pin.get("source_initialization_once").ok_or("bootstrap pin missing source_initialization_once")?;
    let selected = source_init.get("host_select_exact_source_function")
        .ok_or("bootstrap pin missing selected source initializer")?;
    if selected.get("member").and_then(JsonValue::as_str) != Some("scrdrv._bp")
        || selected.get("entry_offset").and_then(JsonValue::as_str) != Some("0x527")
        || source_init.get("callback_body_policy").and_then(JsonValue::as_str)
            != Some("deferred_to_actual_registered_helper_call")
        || source_init.get("all_on_same_vm").and_then(JsonValue::as_bool) != Some(true)
    {
        return Err("bootstrap source initialization contract does not match retained-session semantics".into());
    }
    let required_registration = source_init.get("required_source_registration")
        .ok_or("bootstrap pin missing scrdrv callback registration contract")?;
    if required_registration.get("global_address").and_then(JsonValue::as_str) != Some("0x14E84")
        || required_registration.get("function_offset").and_then(JsonValue::as_str) != Some("0x903")
        || required_registration.get("store_source_pc").and_then(JsonValue::as_str) != Some("0x7AB")
        || required_registration.get("store_complete_pc").and_then(JsonValue::as_str) != Some("0x7B3")
    {
        return Err("bootstrap scrdrv callback registration contract does not match the pinned source".into());
    }
    let expected_programs = ["scrctrl._bp", "scrmsg._bp", "scrslct2._bp", "scrgrp1._bp"];
    let programs = source_init.get("real_program_entry_order").and_then(JsonValue::as_array)
        .ok_or("bootstrap real_program_entry_order must be an array")?;
    if programs.len() != expected_programs.len()
        || programs.iter().zip(expected_programs).any(|(value, expected)| value.as_str() != Some(expected))
    {
        return Err("bootstrap Program entry order does not match the retained-session closure".into());
    }
    let expected_readbacks = [
        "global+0x14E84",
        "global+0x14EFC",
        "global+0x14F04",
        "global+0x13E80+0x151*4",
        "global+0x13E80+0x16E*4",
        "global+0x13E80+0x380*4",
    ];
    let readbacks = source_init.get("required_nonzero_registration_readbacks").and_then(JsonValue::as_array)
        .ok_or("bootstrap required_nonzero_registration_readbacks must be an array")?;
    if readbacks.len() != expected_readbacks.len()
        || readbacks.iter().zip(expected_readbacks).any(|(value, expected)| value.as_str() != Some(expected))
    {
        return Err("bootstrap registration-readback contract does not match the retained-session closure".into());
    }
    Ok(pin)
}

fn init_retained_session(paths: &SessionPaths, session_id: &str, input_pin: &Path, input_sha: &str) -> Result<InitializedSession, String> {
    let pin = validate_bootstrap_pin(input_pin, input_sha)?;
    let archive_path = PathBuf::from(ARCHIVE_PATH);
    let archive_bytes = fs::read(&archive_path).map_err(|e| format!("read read-only sysprg.arc: {e}"))?;
    if archive_bytes.len() != ARCHIVE_BYTES || sha256(&archive_bytes) != ARCHIVE_SHA256 {
        return Err("read-only sysprg.arc archive pin mismatch".into());
    }
    let archive_file = File::open(&archive_path).map_err(|e| format!("open read-only sysprg.arc: {e}"))?;
    let manager = ResourceManager::from_authorized_files(
        PathBuf::from(GAME_ROOT),
        vec![(archive_path, archive_file)],
    ).map_err(|e| format!("index explicit read-only sysprg.arc: {e}"))?;

    let driver = load_member(&manager, "scrdrv._bp", DRIVER_BYTES, DRIVER_SHA256)?;
    let scrctrl = load_member(&manager, "scrctrl._bp", SCRCTRL_BYTES, SCRCTRL_SHA256)?;
    let scrmsg = load_member(&manager, "scrmsg._bp", SCRMSG_BYTES, SCRMSG_SHA256)?;
    let scrslct2 = load_member(&manager, "scrslct2._bp", SCRSLCT2_BYTES, SCRSLCT2_SHA256)?;
    let scrgrp1 = load_member(&manager, "scrgrp1._bp", SCRGRP1_BYTES, SCRGRP1_SHA256)?;

    let mut vm = Vm::new();
    let root = retained_host_trampoline();
    vm.start(&root);
    let root_index = vm.current_program;
    let options = VmRunOptions { max_steps: 1, trace: false, fail_on_stub: true, collect_diagnostics: true };
    let mut api = CandidateApi::default();
    let mut trace = Vec::<String>::new();
    let mut steps = 0usize;
    let mut bootstrap_status: Option<i32> = None;
    let mut driver_started = false;
    let mut driver_returned = false;
    let mut callback903_entered = false;
    let mut callback903_returned = false;
    let mut callback903_entry_depth: Option<usize> = None;
    let mut slot151_entered = false;
    let mut slot151_returned = false;
    let mut slot151_entry_depth: Option<usize> = None;
    let mut init_states = HashMap::<String, (bool, bool)>::new();
    let mut last_report = String::new();

    loop {
        if steps >= MAX_BOOT_STEPS { return Err(format!("bootstrap step limit {MAX_BOOT_STEPS} reached; trace={trace:?}")); }
        let before_name = program_name(&vm).to_string();
        let before_offset = current_offset(&vm);
        let before_pc = vm.pc;
        let before_depth = vm.call_stack.len();
        if before_name == DRIVER_NAME && before_offset == Some(0x1C) && before_depth == 0 {
            break;
        }

        if before_name == DRIVER_NAME && before_pc == 2 && bootstrap_status.is_none() {
            let result = vm.stack.pop().ok_or("Sys80:70 returned without a stack value")?;
            let Value::Int(ok) = result else { return Err(format!("Sys80:70 result was not Int: {}", value_summary(&result))); };
            if ok != 1 || vm.memory.len() < GLOBAL_REQUIRED_END { return Err(format!("Sys80:70 bootstrap invalid: status={ok} global_size=0x{:X} required=0x{GLOBAL_REQUIRED_END:X}", vm.memory.len())); }
            bootstrap_status = Some(ok);
            trace.push(format!("host Sys80:70 exp6 success allocation=0x{GLOBAL_SIZE:X} zeroed=true"));
        }
        if before_name == DRIVER_NAME {
            match before_offset {
                Some(0x17) => vm.stack.push(Value::Program(Arc::new(driver.clone()))),
                Some(0x18) => vm.stack.push(Value::Program(Arc::new(scrctrl.clone()))),
                Some(0x19) => vm.stack.push(Value::Program(Arc::new(scrmsg.clone()))),
                Some(0x1A) => vm.stack.push(Value::Program(Arc::new(scrslct2.clone()))),
                Some(0x1B) => vm.stack.push(Value::Program(Arc::new(scrgrp1.clone()))),
                _ => {}
            }
        }

        let report = vm.run_loaded(&mut api, &options);
        steps += report.steps;
        let after_name = program_name(&vm).to_string();
        let after_offset = current_offset(&vm);
        let after_depth = vm.call_stack.len();
        last_report = format!("stop={:?} program={} pc={} offset={:?} calls={:?} stubs={:?}", report.stop_reason, report.program, report.pc, report.offset, report.calls, report.stubs);

        if before_name == DRIVER_NAME && before_offset == Some(0x17) && after_name == DRIVER {
            let entry = vm.programs[vm.current_program].labels.get(&0x527).copied().ok_or("scrdrv sub_527 label not parsed")?;
            vm.pc = entry;
            driver_started = true;
            trace.push("scrdrv_sub527_host_selected_exact_source_function_offset=0x527".into());
        }
        if before_name == DRIVER && before_offset == Some(0x7AB) { trace.push("scrdrv_sub527_registration_pc=0x7AB push-global-14E84".into()); }
        if before_name == DRIVER && before_offset == Some(0x7B3) { trace.push(format!("scrdrv_sub527_registration_store_complete raw={}", registration_snapshot(&vm, CALLBACK_14E84)?)); }
        if before_name == DRIVER && before_offset == Some(0x903) {
            callback903_entered = true;
            callback903_entry_depth = Some(before_depth);
            trace.push(format!("sub903_body_entry_observed_during_bootstrap stack={} depth={before_depth}", values_summary(&vm.stack)));
        }
        if before_name == DRIVER && before_offset == Some(0x95B) { trace.push("sub903_body_return_site_observed_during_bootstrap=0x95B".into()); }
        if before_name == DRIVER && callback903_entered && !callback903_returned
            && callback903_entry_depth.is_some_and(|entry_depth| after_depth < entry_depth) {
            callback903_returned = true;
            trace.push(format!("sub903_body_return_observed_during_bootstrap from=0x{:X} to={after_name}@{after_offset:?} value={}",
                before_offset.unwrap_or_default(), vm.stack.last().map(value_summary).unwrap_or_else(|| "<empty>".into())));
        }
        if before_name == DRIVER && before_offset == Some(0x85D) && after_name == DRIVER_NAME {
            driver_returned = true;
            trace.push("scrdrv_sub527_actual_return_pc=0x85D".into());
        }
        if before_name == SCRMSG && before_offset == Some(0x2367) {
            slot151_entered = true;
            slot151_entry_depth = Some(before_depth);
            trace.push(format!("slot151_sub2367_body_entry_observed_during_bootstrap stack={} depth={before_depth}", values_summary(&vm.stack)));
        }
        if before_name == SCRMSG && slot151_entered && !slot151_returned
            && slot151_entry_depth.is_some_and(|entry_depth| after_depth < entry_depth) {
            slot151_returned = true;
            trace.push(format!("slot151_sub2367_body_return_observed_during_bootstrap to={after_name}@{after_offset:?} value={}",
                vm.stack.last().map(value_summary).unwrap_or_else(|| "<empty>".into())));
        }
        if before_name == DRIVER_NAME && (0x18..=0x1B).contains(&before_offset.unwrap_or_default()) && after_name != DRIVER_NAME {
            init_states.entry(after_name.clone()).or_insert((true, false));
            trace.push(format!("program_init_entered_same_vm={after_name}"));
        }
        if before_name != DRIVER_NAME && after_name == DRIVER_NAME && after_depth < before_depth && (0x19..=0x1C).contains(&after_offset.unwrap_or_default()) {
            let previous = match before_name.as_str() { SCRCTRL => SCRCTRL, SCRMSG => SCRMSG, SCRSLCT2 => SCRSLCT2, SCRGRP1 => SCRGRP1, other => other };
            if let Some(state) = init_states.get_mut(previous) { state.1 = true; }
            trace.push(format!("program_init_returned_same_vm={previous} root_offset={after_offset:?}"));
            let registrations: &[(&str, usize)] = match previous {
                SCRCTRL => &[("global+0x14EFC", SCRCTRL_14EFC), ("global+0x14F04", SCRCTRL_14F04)],
                SCRMSG => &[("slot151", SLOT_151)],
                SCRSLCT2 => &[("slot16E", SLOT_16E)],
                SCRGRP1 => &[("slot380", SLOT_380)],
                _ => &[],
            };
            for (label, address) in registrations {
                trace.push(format!(
                    "program_init_registration_readback member={previous} field={label} {}",
                    registration_snapshot(&vm, *address)?
                ));
            }
        }
        if report.stop_reason.is_fatal() { return Err(format!("bootstrap fatal {last_report}; trace={trace:?}")); }
        if report.stop_reason != VmStopReason::WatchdogExceeded && report.stop_reason != VmStopReason::QuantumExhausted {
            return Err(format!("bootstrap stopped before source init sentinel: {last_report}; trace={trace:?}"));
        }
    }

    let required_init = [SCRCTRL, SCRMSG, SCRSLCT2, SCRGRP1];
    let missing = required_init.iter().filter(|name| !init_states.get(**name).is_some_and(|state| state.0 && state.1)).copied().collect::<Vec<_>>();
    let required_registrations = [
        ("scrdrv callback 14E84", CALLBACK_14E84),
        ("scrctrl callback 14EFC", SCRCTRL_14EFC),
        ("scrctrl callback 14F04", SCRCTRL_14F04),
        ("scrmsg slot 151", SLOT_151),
        ("scrslct2 slot 16E", SLOT_16E),
        ("scrgrp1 slot 380", SLOT_380),
    ];
    let mut missing_registrations = Vec::new();
    for (label, address) in required_registrations {
        let raw = u32_at(&vm.memory, address)?;
        trace.push(format!(
            "bootstrap_registration_readback label={label} {}",
            registration_snapshot(&vm, address)?
        ));
        if raw == 0 { missing_registrations.push(label); }
    }
    if bootstrap_status != Some(1) || !driver_started || !driver_returned || !missing.is_empty() || !missing_registrations.is_empty() {
        return Err(format!("retained bootstrap closure incomplete: bootstrap={bootstrap_status:?} driver={driver_started}/{driver_returned} callback_bodies_observed_during_bootstrap=sub903:{callback903_entered}/{callback903_returned},slot151:{slot151_entered}/{slot151_returned} missing_program_init={missing:?} missing_registrations={missing_registrations:?} trace={trace:?}"));
    }
    if u32_at(&vm.memory, RING_DEPTH)? != 0 { return Err("bootstrap left nonempty source ring".into()); }
    trace.push(format!("root_yield_sentinel=0x1C program_index={root_index} call_depth={} operand_stack={}", vm.call_stack.len(), values_summary(&vm.stack)));

    let receipt = json!({
        "schema": "np-retained-backend-bootstrap-receipt/1",
        "claim_class": "explicit_host_bootstrap_candidate_not_original_route_equivalence",
        "session_id": session_id,
        "backend_session_id": format!("np-retained-vm:{session_id}"),
        "vm_instance_id": format!("np-retained-vm:{session_id}"),
        "process_id": std::process::id(),
        "core_commit": CORE_COMMIT,
        "input_pin_path": input_pin.display().to_string(),
        "input_pin_sha256": input_sha,
        "host_bootstrap": {"api":"target-1.539 SysCall 80:70", "exp":6, "global_bytes":GLOBAL_SIZE, "required_end_exclusive":GLOBAL_REQUIRED_END, "return":bootstrap_status, "explicit_host_setup":true, "original_caller_observed":false},
        "source_initialization_once": {
            "sub527_host_selected":true, "14e84_store_pc":"0x7B3",
            "callback_body_policy":"deferred_to_actual_registered_helper_call",
            "callback_bodies_observed_during_bootstrap":{"sub903_entered":callback903_entered,"sub903_returned":callback903_returned,"slot151_entered":slot151_entered,"slot151_returned":slot151_returned},
            "programs_initialized":[SCRCTRL,SCRMSG,SCRSLCT2,SCRGRP1], "same_vm":true
        },
        "actual_event_payloads_in_bootstrap": "none",
        "trace": trace,
        "final_vm_boundary": {"program":DRIVER_NAME, "offset":"0x1C", "call_depth":vm.call_stack.len(), "operand_stack":values_summary(&vm.stack), "ring_depth":u32_at(&vm.memory,RING_DEPTH)?},
        "last_vm_report":last_report,
        "original_bgi_runtime_observed":false,
        "source_wrapper_return_observed":false,
    });
    if pin.get("event_payloads").is_none() { return Err("bootstrap pin must explicitly state event_payloads=none".into()); }
    let receipt_sha = sha256(&json_bytes(&receipt)?);
    let receipt_path = paths.bootstrap_receipt.display().to_string();
    let ready = json!({
        "schema":"np-retained-backend-ready/1", "ready":1, "status":"bootstrapped",
        "session_id":session_id, "backend_session_id":format!("np-retained-vm:{session_id}"), "vm_instance_id":format!("np-retained-vm:{session_id}"),
        "process_id":std::process::id(), "bootstrap_receipt_ref":receipt_path, "bootstrap_receipt_sha256":receipt_sha,
        "root_program":DRIVER_NAME, "yield_sentinel_offset":"0x1C", "initialized_once":true, "event_payloads_seeded":false,
        "callback_body_policy":"deferred_to_actual_registered_helper_call",
    });
    Ok(InitializedSession {
        session: RetainedSession {
            id: session_id.to_string(), vm_id: format!("np-retained-vm:{session_id}"), vm, api, root_index,
            bootstrap_receipt_path: receipt_path, bootstrap_receipt_sha256: receipt_sha, calls_completed:0,
            semantic_initialized:false,semantic_pending:false,semantic_clock:None,semantic_call_ids:Vec::new(),wave_stage:String::new(),wave_idle_pending:false,
        },
        bootstrap_receipt: receipt,
        ready,
    })
}

fn validate_request(request: &JsonValue, session_id: &str) -> Result<(String, u32, Vec<i32>, u64), String> {
    if json_string(request, "session_id")? != session_id { return Err("request session_id does not match this retained VM".into()); }
    let call_id = json_string(request, "call_id")?.to_string();
    safe_component(&call_id, "call_id")?;
    let event_id = json_string(request, "event_id")?;
    let source_id = json_string(request, "source_id")?;
    let source_sha = json_string(request, "source_sha")?;
    let framework_sha = json_string(request, "framework_sha")?;
    let framework_export = json_string(request, "framework_export")?;
    let source_offset = json_u64(request, "source_offset")?;
    let dispatch_offset = json_u64(request, "dispatch_offset")?;
    let caller_next_offset = json_u64(request, "caller_next_offset")?;
    let framework_entry_offset = json_u64(request, "framework_entry_offset")?;
    let slot = json_u64(request, "slot_or_selector")?;
    let _ = (source_offset, caller_next_offset, framework_entry_offset);
    let ring = request.get("ring_cells_bottom_to_top").and_then(JsonValue::as_array).ok_or("ring_cells_bottom_to_top must be an array")?
        .iter().map(|v| v.as_i64().and_then(|v| i32::try_from(v).ok()).ok_or_else(|| "ring cell must fit signed i32".to_string())).collect::<Result<Vec<_>,_>>()?;

    let valid = if slot == 0x16E {
        event_id == "np-bgi-1539-asuka-source-v1_np_fadess_00007c"
            && source_id == "np_fadess" && source_sha == "01e07b4176a52a27b19b2fc2d7b37a85ec26377024f68e60740a47b9652f451e"
            && source_offset == 0x6C && dispatch_offset == 0x7C && caller_next_offset == 0x80
            && framework_sha == "bd36809703ad4ff4aeef5fdbca87e0e0c113509541051cd40c0a79fb3427e8e9"
            && framework_export == "_FadeSceneSkipping" && framework_entry_offset == 0x72D0
            && ring == [300]
    } else if slot == 0x380 {
        event_id == "np_a01_a0_0000CC_drawfilm" && source_id == "np_a01_a0"
            && source_sha == EVENT_SHA256 && source_offset == 0xCC && dispatch_offset == 0x104 && caller_next_offset == 0x108
            && framework_sha == "bd36809703ad4ff4aeef5fdbca87e0e0c113509541051cd40c0a79fb3427e8e9"
            && framework_entry_offset == 0x2F40
            && ring == [0,0,0,256,0,0,0,0]
            && framework_export == "_DrawFilm"
    } else { false };
    if !valid { return Err("request event/source/framework/slot/ring does not match a pinned retained-session source call contract".into()); }
    Ok((call_id, slot as u32, ring, dispatch_offset))
}

fn run_source_slot(session: &mut RetainedSession, request: &JsonValue, paths: &SessionPaths) -> Result<SlotOutput, String> {
    let (call_id, slot, cells, dispatch_offset) = validate_request(request, &session.id)?;
    let root_name = DRIVER_NAME;
    let current = current_offset(&session.vm);
    if session.vm.current_program != session.root_index || program_name(&session.vm) != root_name || current != Some(0x1C) || !session.vm.call_stack.is_empty() {
        return Err(format!("retained session was not at yield sentinel: program={} offset={current:?} depth={}", program_name(&session.vm), session.vm.call_stack.len()));
    }
    let stack_before = session.vm.stack.clone();
    let stack_before_summary = values_summary(&stack_before);
    let stack_before_sha256 = sha256(stack_before_summary.as_bytes());
    let stack_before_depth = stack_before.len();
    let stack_before_tail = stack_before.iter().rev().take(8).map(value_summary).collect::<Vec<_>>();
    let ring_before = u32_at(&session.vm.memory, RING_DEPTH)?;
    if ring_before != 0 { return Err(format!("source ring not empty before request: depth={ring_before}")); }
    put_u32(&mut session.vm.memory, RING_DEPTH, cells.len() as u32)?;
    for (index, value) in cells.iter().enumerate() { put_u32(&mut session.vm.memory, RING_CELL0 + index * 4, *value as u32)?; }
    let entry_label = if slot == 0x16E { 0x20 } else { 0x30 };
    let return_label = if slot == 0x16E { 0x28 } else { 0x38 };
    session.vm.pc = session.vm.programs[session.root_index].labels.get(&entry_label).copied().ok_or("retained root dispatch label missing")?;
    let options = VmRunOptions { max_steps:1, trace:false, fail_on_stub:true, collect_diagnostics:true };
    let mut steps=0usize;
    let mut entry_program: Option<String>=None;
    let mut entry_pc: Option<u32>=None;
    let mut exit_program: Option<String>=None;
    let mut exit_pc: Option<u32>=None;
    let mut callback903_entry_depth: Option<usize>=None;
    let mut callback903_returned=false;
    let mut callback903_return_value: Option<String>=None;
    let mut slot151_entry_depth: Option<usize>=None;
    let mut slot151_returned=false;
    let mut slot151_return_value: Option<String>=None;
    let mut trace=Vec::<String>::new();
    let mut last_report=String::new();
    let graph_start=session.api.graph_trace.len();
    while steps < MAX_CALL_STEPS {
        let before_name=program_name(&session.vm).to_string();
        let before_offset=current_offset(&session.vm);
        let before_depth=session.vm.call_stack.len();
        if before_name != root_name && entry_program.is_none() { entry_program=Some(before_name.clone()); entry_pc=before_offset; }
        if before_name == root_name && before_offset == Some(return_label) && steps > 0 { break; }
        let report=session.vm.run_loaded(&mut session.api,&options);
        steps+=report.steps;
        let after_name=program_name(&session.vm).to_string();
        let after_offset=current_offset(&session.vm);
        let after_depth=session.vm.call_stack.len();
        last_report=format!("stop={:?} program={} pc={} offset={:?} calls={:?} stubs={:?}",report.stop_reason,report.program,report.pc,report.offset,report.calls,report.stubs);
        if report.stop_reason.is_fatal() { return Err(format!("retained source slot dispatch fatal: {last_report}")); }
        if report.stop_reason != VmStopReason::WatchdogExceeded && report.stop_reason != VmStopReason::QuantumExhausted {
            return Err(format!("retained source slot stopped before normal return: {last_report}"));
        }
        if before_name == DRIVER && before_offset == Some(0x903) {
            callback903_entry_depth=Some(before_depth);
            trace.push(format!("registered_callback_14E84_sub903_entry stack={}",values_summary(&session.vm.stack)));
        }
        if before_name == DRIVER && !callback903_returned
            && callback903_entry_depth.is_some_and(|entry_depth| after_depth < entry_depth) {
            callback903_returned=true;
            callback903_return_value=session.vm.stack.last().map(value_summary);
            trace.push(format!("registered_callback_14E84_sub903_return to={after_name}@{after_offset:?} value={callback903_return_value:?}"));
        }
        if before_name == SCRMSG && before_offset == Some(0x2367) {
            slot151_entry_depth=Some(before_depth);
            trace.push(format!("registered_slot151_sub2367_entry stack={}",values_summary(&session.vm.stack)));
        }
        if before_name == SCRMSG && !slot151_returned
            && slot151_entry_depth.is_some_and(|entry_depth| after_depth < entry_depth) {
            slot151_returned=true;
            slot151_return_value=session.vm.stack.last().map(value_summary);
            trace.push(format!("registered_slot151_sub2367_return to={after_name}@{after_offset:?} value={slot151_return_value:?}"));
        }
        if before_name == root_name && before_offset == Some(if slot==0x16E {0x27} else {0x37}) {
            trace.push(format!("root_indirect_slot_call_dispatched selector=0x{slot:X} ring_cells={cells:?}"));
        }
        if before_name != root_name && after_name == root_name && after_depth < before_depth {
            exit_program=Some(before_name.clone());
            exit_pc=before_offset;
            trace.push(format!("helper_return_to_root from={before_name}@{before_offset:?} resume={after_offset:?}"));
        }
    }
    let returned = current_offset(&session.vm)==Some(return_label) && session.vm.current_program==session.root_index && session.vm.call_stack.is_empty();
    if !returned { return Err(format!("slot 0x{slot:X} did not return to root continuation: program={} offset={:?} depth={} steps={steps}",program_name(&session.vm),current_offset(&session.vm),session.vm.call_stack.len())); }
    let ring_after=u32_at(&session.vm.memory,RING_DEPTH)?;
    if ring_after!=0 { return Err(format!("slot 0x{slot:X} returned with ring depth {ring_after}")); }
    let stack_after=values_summary(&session.vm.stack);
    let stack_after_sha256=sha256(stack_after.as_bytes());
    let stack_after_depth=session.vm.stack.len();
    let stack_after_tail=session.vm.stack.iter().rev().take(8).map(value_summary).collect::<Vec<_>>();
    let stack_baseline_prefix_preserved=session.vm.stack.get(..stack_before_depth)==Some(stack_before.as_slice());
    let graph_delta=session.api.graph_trace[graph_start..].to_vec();
    let filter_state=session.api.filters.iter().map(|(handle,object)| json!({
        "handle":format!("0x{:08X}",*handle as u32),"class":object.target_class,"target_native_size":object.target_native_size,
        "allocated_and_registered":object.allocated_and_registered,"raw_config":object.raw_config.as_ref().map(|config| json!({
            "color_or_value":config.color_or_value,"second_value":config.second_value,"fourth_sentinel":config.fourth_sentinel,
            "fifth_reserved":config.fifth_reserved,"cached_filter_value":config.cached_filter_value,"priority":config.priority
        })),"display_state_value":object.display_state_value
    })).collect::<Vec<_>>();
    let receipt_path=paths.responses.join(format!("{call_id}.receipt.json"));
    let receipt=json!({
        "schema":"np-retained-backend-slot-call-receipt/1","claim_class":"source_model_backend_helper_call_completion_not_source_wrapper_return",
        "backend_session_id":session.vm_id,"vm_instance_id":session.vm_id,"session_id":session.id,"process_id":std::process::id(),"vm_call_id":call_id,
        "event_id":json_string(request,"event_id")?,"source_id":json_string(request,"source_id")?,"source_sha":json_string(request,"source_sha")?,
        "source_offset":request.get("source_offset").cloned().unwrap_or(JsonValue::Null),"dispatch_offset":format!("0x{dispatch_offset:X}"),
        "caller_next_offset":request.get("caller_next_offset").cloned().unwrap_or(JsonValue::Null),
        "framework_sha":json_string(request,"framework_sha")?,"framework_export":json_string(request,"framework_export")?,
        "framework_entry_offset":request.get("framework_entry_offset").cloned().unwrap_or(JsonValue::Null),"slot_or_selector":format!("0x{slot:X}"),
        "ring_cells_bottom_to_top":cells,"ring_depth_before":ring_before,"ring_depth_after":ring_after,
        "actual_entry_program":entry_program,"actual_entry_pc":entry_pc.map(|v|format!("0x{v:X}")),
        "actual_exit_program":exit_program,"actual_exit_pc":exit_pc.map(|v|format!("0x{v:X}")),
        "actual_entry_pc_numeric":entry_pc,"actual_exit_pc_numeric":exit_pc,
        "normal_completion":returned,"completion_status":"normal","session_continuity":"same_retained_backend_session",
        "session_bootstrap_receipt_ref":session.bootstrap_receipt_path,"session_bootstrap_receipt_sha256":session.bootstrap_receipt_sha256,
        "source_model_wrapper_return_observed":false,"source_call_returned":false,"source_bcs_wrapper_body_executed":false,
        "original_bgi_runtime_observed":false,"original_bgi_source_call_returned":false,"sink_accepted":false,"rendered_pixels_observed":false,
        "registered_callback_bodies":{
            "14e84_sub903":{"entered":callback903_entry_depth.is_some(),"returned":callback903_returned,"return_value":callback903_return_value},
            "slot151_sub2367":{"entered":slot151_entry_depth.is_some(),"returned":slot151_returned,"return_value":slot151_return_value}
        },
        "operand_stack_before_helper":{"depth":stack_before_depth,"summary_sha256":stack_before_sha256,"top_to_bottom_tail":stack_before_tail},
        "operand_stack_after_helper":stack_after,"operand_stack_after_helper_depth":stack_after_depth,
        "operand_stack_after_helper_sha256":stack_after_sha256,"operand_stack_after_helper_top_to_bottom_tail":stack_after_tail,
        "operand_stack_baseline_prefix_preserved":stack_baseline_prefix_preserved,"call_stack_depth_after_helper":session.vm.call_stack.len(),
        "graph_calls_delta":graph_delta,"candidate_filter_state":filter_state,"vm_steps":steps,"last_vm_report":last_report,"trace":trace,
    });
    let receipt_sha=sha256(&json_bytes(&receipt)?);
    let receipt_path_string=receipt_path.display().to_string();
    let response=json!({
        "ok":1,"status":"completed","backend_session_id":session.vm_id,"session_id":session.id,"vm_instance_id":session.vm_id,
        "vm_call_id":call_id,"event_id":json_string(request,"event_id")?,"slot_or_selector":slot,
        "ring_cells_bottom_to_top":cells,"actual_entry_pc":entry_pc,"actual_exit_pc":exit_pc,
        "completion_status":"normal",
        "session_continuity":"same_retained_backend_session","session_bootstrap_receipt_ref":session.bootstrap_receipt_path,
        "session_bootstrap_receipt_sha256":session.bootstrap_receipt_sha256,"original_bgi_runtime_observed":false,
        "receipt_path":receipt_path_string,"receipt_sha256":receipt_sha,"call_receipt":receipt,
    });
    let response_path=paths.responses.join(format!("{call_id}.json"));
    Ok(SlotOutput { response, receipt, response_path, receipt_path, receipt_sha256:receipt_sha })
}

fn finish_source_slot(session: &mut RetainedSession) -> Result<(), String> {
    session.calls_completed+=1;
    session.vm.pc=session.vm.programs[session.root_index].labels.get(&0x1C).copied().ok_or("retained root yield sentinel label missing")?;
    Ok(())
}

fn id_matches(path: &Path, session_id: &str) -> Result<(), String> {
    let value=read_json(path)?;
    if json_string(&value,"session_id")?!=session_id { return Err("session ID mismatch".into()); }
    Ok(())
}

fn make_bootstrap_failure(session_id: &str, error: &str) -> JsonValue {
    json!({
        "schema":"np-retained-backend-bootstrap-failure/1","status":"failed",
        "session_id":session_id,"process_id":std::process::id(),"error":error,
        "ready":false,"event_payloads_seeded":false,
    })
}

fn make_close_receipt(session: &RetainedSession, close_id: &str) -> JsonValue {
    json!({
        "schema":"np-retained-backend-close-receipt/1","status":"closed","session_id":session.id,
        "backend_session_id":session.vm_id,"vm_instance_id":session.vm_id,"process_id":std::process::id(),
        "close_id":close_id,"calls_completed":session.calls_completed,"bootstrap_receipt_ref":session.bootstrap_receipt_path,
        "bootstrap_receipt_sha256":session.bootstrap_receipt_sha256,"same_vm_preserved_across_calls":true,
        "normal_lifecycle_close":true,
        "semantic_call_pending_at_close":session.semantic_pending,
        "semantic_calls_completed_or_polled":session.semantic_call_ids.len(),
        "remaining_source_filters":session.api.filters.len(),
        "remaining_source_wave":session.api.wave.as_ref().map(|w|json!({"mode":w.mode(),"bitmap_count":w.bitmaps.len(),"wave_slots":w.waves.len(),"pending_controls":w.motions.values().filter(|m|m.completion.is_none()).count(),"source_tasks_lifetime":"retained VM owned; dropped on backend close; not a natural original engine quit"})),
    })
}

fn write_bootstrap_files(paths: &SessionPaths, initialized: &InitializedSession) -> Result<(), String> {
    let receipt_sha=write_json(&paths.bootstrap_receipt,&initialized.bootstrap_receipt)?;
    if receipt_sha!=initialized.session.bootstrap_receipt_sha256 { return Err("bootstrap receipt SHA changed while writing".into()); }
    write_json(&paths.root.join("session.ready.json"),&initialized.ready)?;
    write_tjs(&paths.root.join("session.ready.tjs"),"NP_RetainedBackendReady",&initialized.ready)?;
    Ok(())
}

fn emit_transport_line(writer: &mut impl Write, line: &JsonValue) -> Result<(), String> {
    let encoded=serde_json::to_string(line).map_err(|e|format!("serialize retained stdio line: {e}"))?;
    writer.write_all(encoded.as_bytes()).map_err(|e|format!("write retained stdio line: {e}"))?;
    writer.write_all(b"\n").map_err(|e|format!("terminate retained stdio line: {e}"))?;
    writer.flush().map_err(|e|format!("flush retained stdio line: {e}"))
}

fn stdio_failure(writer: &mut impl Write, session_id: &str, error: &str) -> Result<(), String> {
    let failure=make_bootstrap_failure(session_id,error);
    let json_text=json_text(&failure)?;
    let tjs_text=tjs_binding("NP_RetainedBackendFailure",&failure)?;
    emit_transport_line(writer,&json!({
        "transport":"np-retained-session-stdio/1","kind":"failure",
        "json_text":json_text,"tjs_text":tjs_text,
    }))
}

fn serve(args: &[String]) -> Result<(), String> {
    let root=PathBuf::from(arg_value(args,"--session-dir")?);
    let session_id=arg_value(args,"--session-id")?;
    safe_component(&session_id,"session_id")?;
    let input_pin=PathBuf::from(arg_value(args,"--input-pin")?);
    let input_sha=arg_value(args,"--input-pin-sha256")?;
    if root.exists() { return Err(format!("serve requires a fresh session directory; already exists: {}",root.display())); }
    fs::create_dir_all(&root).map_err(|e|format!("create fresh session dir {}: {e}",root.display()))?;
    let paths=session_paths(root);
    fs::create_dir_all(&paths.requests).map_err(|e|format!("create request dir: {e}"))?;
    fs::create_dir_all(&paths.responses).map_err(|e|format!("create response dir: {e}"))?;
    let mut session=match init_retained_session(&paths,&session_id,&input_pin,&input_sha) {
        Ok(initialized)=>{
            write_bootstrap_files(&paths,&initialized)?;
            initialized.session
        }
        Err(error)=>{
            let failure=make_bootstrap_failure(&session_id,&error);
            write_json(&paths.root.join("session.failed.json"),&failure)?;
            write_tjs(&paths.root.join("session.failed.tjs"),"NP_RetainedBackendFailure",&failure)?;
            return Err("retained bootstrap failed; see session.failed.json".into());
        }
    };
    let started=Instant::now();
    let max_lifetime=Duration::from_secs(3600);
    loop {
        if started.elapsed()>max_lifetime { return Err("retained backend session exceeded 3600 second lifetime".into()); }
        let close_path=paths.root.join("close-request.json");
        if close_path.exists() {
            id_matches(&close_path,&session.id)?;
            let close=read_json(&close_path)?;
            let close_id=json_string(&close,"close_id")?;
            safe_component(close_id,"close_id")?;
            let final_receipt=make_close_receipt(&session,close_id);
            write_json(&paths.root.join("session.final.json"),&final_receipt)?;
            write_tjs(&paths.root.join("session.closed.tjs"),"NP_RetainedBackendCloseReceipt",&final_receipt)?;
            println!("SESSION_CLOSED session_id={} calls_completed={} vm_id={}",session.id,session.calls_completed,session.vm_id);
            return Ok(());
        }
        let mut entries=fs::read_dir(&paths.requests).map_err(|e|format!("read request queue: {e}"))?
            .filter_map(Result::ok).map(|entry|entry.path()).filter(|path|path.extension().is_some_and(|ext|ext=="json"))
            .collect::<Vec<_>>();
        entries.sort();
        for request_path in entries {
            let done_path=request_path.with_extension("done");
            if done_path.exists() { continue; }
            let request=read_json(&request_path)?;
            match run_source_slot(&mut session,&request,&paths) {
                Ok(output)=>{
                    let receipt_sha=write_json(&output.receipt_path,&output.receipt)?;
                    if receipt_sha!=output.receipt_sha256 { return Err("slot receipt SHA changed while writing".into()); }
                    write_json(&output.response_path,&output.response)?;
                    let call_id=json_string(&request,"call_id")?;
                    write_tjs(&paths.responses.join(format!("{call_id}.tjs")),"NP_RetainedBackendLastResponse",&output.response)?;
                    write_tjs(&paths.responses.join(format!("{call_id}.receipt.tjs")),"NP_RetainedBackendLastReceipt",&output.receipt)?;
                    finish_source_slot(&mut session)?;
                }
                Err(error)=>{
                    let failure=json!({"ok":0,"status":"error","session_id":session.id,"backend_session_id":session.vm_id,"error":error});
                    let call_id=request.get("call_id").and_then(JsonValue::as_str).unwrap_or("invalid-call");
                    let safe_id=if safe_component(call_id,"call_id").is_ok(){call_id}else{"invalid-call"};
                    write_json(&paths.responses.join(format!("{safe_id}.json")),&failure)?;
                    write_tjs(&paths.responses.join(format!("{safe_id}.tjs")),"NP_RetainedBackendLastResponse",&failure)?;
                }
            }
            write_atomic(&done_path,b"completed\n")?;
        }
        thread::sleep(Duration::from_millis(POLL_MS));
    }
}

fn serve_stdio(args: &[String]) -> Result<(), String> {
    let root=PathBuf::from(arg_value(args,"--session-dir")?);
    let session_id=arg_value(args,"--session-id")?;
    safe_component(&session_id,"session_id")?;
    let input_pin=PathBuf::from(arg_value(args,"--input-pin")?);
    let input_sha=arg_value(args,"--input-pin-sha256")?;
    if !root.is_dir() { return Err(format!("stdio host must create session directory before launch: {}",root.display())); }
    let paths=session_paths(root);
    let stdout=std::io::stdout();
    let mut writer=stdout.lock();
    let initialized=match init_retained_session(&paths,&session_id,&input_pin,&input_sha) {
        Ok(initialized)=>initialized,
        Err(error)=>{
            stdio_failure(&mut writer,&session_id,&error)?;
            return Err("retained stdio bootstrap failed; see failure frame".into());
        }
    };
    let receipt_json_text=json_text(&initialized.bootstrap_receipt)?;
    let ready_json_text=json_text(&initialized.ready)?;
    let ready_tjs_text=tjs_binding("NP_RetainedBackendReady",&initialized.ready)?;
    emit_transport_line(&mut writer,&json!({
        "transport":"np-retained-session-stdio/1","kind":"ready",
        "json_text":ready_json_text,"tjs_text":ready_tjs_text,
        "bootstrap_receipt_json_text":receipt_json_text,
        "bootstrap_receipt_sha256":initialized.session.bootstrap_receipt_sha256,
    }))?;
    let mut session=initialized.session;
    let stdin=std::io::stdin();
    let mut reader=BufReader::new(stdin.lock());
    let mut line=String::new();
    loop {
        line.clear();
        let read=reader.read_line(&mut line).map_err(|e|format!("read retained stdio request: {e}"))?;
        if read==0 { return Err("retained stdio input closed before close request".into()); }
        let text=line.trim();
        if text.is_empty() { return Err("retained stdio request line is empty".into()); }
        let request:JsonValue=serde_json::from_str(text).map_err(|e|format!("parse retained stdio request JSON: {e}"))?;
        if request.get("close_id").is_some() {
            if json_string(&request,"session_id")?!=session.id { return Err("stdio close session ID mismatch".into()); }
            let close_id=json_string(&request,"close_id")?;
            safe_component(close_id,"close_id")?;
            let final_receipt=make_close_receipt(&session,close_id);
            let close_json_text=json_text(&final_receipt)?;
            let close_tjs_text=tjs_binding("NP_RetainedBackendCloseReceipt",&final_receipt)?;
            emit_transport_line(&mut writer,&json!({
                "transport":"np-retained-session-stdio/1","kind":"close",
                "json_text":close_json_text,"tjs_text":close_tjs_text,
            }))?;
            return Ok(());
        }
        if request.get("semantic_operation").is_some() {
            let output=if request["semantic_operation"].as_str().is_some_and(|op|op.starts_with("wave_")){wave_services::service(&mut session,&request,&paths)}else{semantic_calls::service(&mut session,&request,&paths)};
            let response=match output {Ok(v)=>v,Err(e)=>json!({"ok":0,"status":"error","session_id":session.id,"backend_session_id":session.vm_id,"error":e})};
            let call_id=json_string(&request,"call_id")?;safe_component(call_id,"call_id")?;
            let (response,presentation)=if response["ok"]==1 && session.api.wave.is_some() && request["diagnostic_omit_pixels"]!=true{wave_services::presentation(&session,response,&paths,call_id)?}else{(response,None)};
            let receipt_text=json_text(&response)?;
            let mut binding=response.clone();
            binding["receipt_path"]=json!(paths.responses.join(format!("{call_id}.receipt.json")));
            binding["receipt_sha256"]=json!(sha256(receipt_text.as_bytes()));
            emit_transport_line(&mut writer,&json!({"transport":"np-retained-session-stdio/1","kind":"response",
                "json_text":json_text(&binding)?,"tjs_text":tjs_binding("NP_RetainedBackendLastResponse",&binding)?,
                "receipt_json_text":receipt_text,"receipt_tjs_text":tjs_binding("NP_RetainedBackendLastReceipt",&response)?,"presentation":presentation}))?;
            continue;
        }
        match run_source_slot(&mut session,&request,&paths) {
            Ok(output)=>{
                let response_json_text=json_text(&output.response)?;
                let receipt_json_text=json_text(&output.receipt)?;
                let response_tjs_text=tjs_binding("NP_RetainedBackendLastResponse",&output.response)?;
                let receipt_tjs_text=tjs_binding("NP_RetainedBackendLastReceipt",&output.receipt)?;
                emit_transport_line(&mut writer,&json!({
                    "transport":"np-retained-session-stdio/1","kind":"response",
                    "json_text":response_json_text,"tjs_text":response_tjs_text,
                    "receipt_json_text":receipt_json_text,"receipt_tjs_text":receipt_tjs_text,
                }))?;
                finish_source_slot(&mut session)?;
            }
            Err(error)=>{
                let failure=json!({"ok":0,"status":"error","session_id":session.id,"backend_session_id":session.vm_id,"error":error});
                let response_json_text=json_text(&failure)?;
                let response_tjs_text=tjs_binding("NP_RetainedBackendLastResponse",&failure)?;
                emit_transport_line(&mut writer,&json!({
                    "transport":"np-retained-session-stdio/1","kind":"response",
                    "json_text":response_json_text,"tjs_text":response_tjs_text,
                }))?;
            }
        }
    }
}

fn submit(args: &[String]) -> Result<(), String> {
    let root=PathBuf::from(arg_value(args,"--session-dir")?);
    let session_id=arg_value(args,"--session-id")?;
    let call_id=arg_value(args,"--call-id")?;
    safe_component(&session_id,"session_id")?;
    safe_component(&call_id,"call_id")?;
    let ready=read_json(&root.join("session.ready.json"))?;
    if json_string(&ready,"session_id")?!=session_id || ready.get("ready").and_then(JsonValue::as_i64)!=Some(1) { return Err("retained backend session is not ready or ID mismatched".into()); }
    let ring=arg_value(args,"--ring-cells-bottom-to-top")?.split(',').filter(|v|!v.is_empty()).map(|v|v.parse::<i32>().map_err(|e|format!("invalid ring cell {v:?}: {e}"))).collect::<Result<Vec<_>,_>>()?;
    let slot=parse_offset(&arg_value(args,"--slot-or-selector")?,"slot-or-selector")?;
    let request=json!({
        "schema":"np-retained-backend-slot-request/1","session_id":session_id,"call_id":call_id,
        "event_id":arg_value(args,"--event-id")?,"source_id":arg_value(args,"--source-id")?,"source_sha":arg_value(args,"--source-sha")?,
        "source_offset":parse_offset(&arg_value(args,"--source-offset")?,"source-offset")?,
        "dispatch_offset":parse_offset(&arg_value(args,"--dispatch-offset")?,"dispatch-offset")?,
        "caller_next_offset":parse_offset(&arg_value(args,"--caller-next-offset")?,"caller-next-offset")?,
        "framework_sha":arg_value(args,"--framework-sha")?,"framework_export":arg_value(args,"--framework-export")?,
        "framework_entry_offset":parse_offset(&arg_value(args,"--framework-entry-offset")?,"framework-entry-offset")?,
        "slot_or_selector":slot,"ring_cells_bottom_to_top":ring,
    });
    let request_dir=root.join("requests");
    if !request_dir.is_dir() { return Err("retained session request directory not found".into()); }
    let path=request_dir.join(format!("{call_id}.json"));
    if path.exists() { return Err(format!("call id already submitted: {call_id}")); }
    write_json(&path,&request)?;
    println!("REQUEST_SUBMITTED session_id={session_id} call_id={call_id} request={}",path.display());
    Ok(())
}

fn close(args: &[String]) -> Result<(), String> {
    let root=PathBuf::from(arg_value(args,"--session-dir")?);
    let session_id=arg_value(args,"--session-id")?;
    safe_component(&session_id,"session_id")?;
    let close_id=arg_value(args,"--close-id")?;
    safe_component(&close_id,"close_id")?;
    let ready=read_json(&root.join("session.ready.json"))?;
    if json_string(&ready,"session_id")?!=session_id { return Err("close session ID mismatch".into()); }
    write_json(&root.join("close-request.json"),&json!({"session_id":session_id,"close_id":close_id}))?;
    println!("CLOSE_REQUESTED session_id={session_id} close_id={close_id}");
    Ok(())
}

pub(super) fn run(command: &str, args: &[String]) -> Result<(), String> {
    match command { "serve" => serve(args), "serve-stdio" => serve_stdio(args), "submit" => submit(args), "close" => close(args), _ => Err(format!("unknown retained-session command {command:?}")) }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sha256_hex_pin_comparison_ignores_hex_letter_case_only() {
        let lowercase = "bd5e634dde75fefca1ba88e16364347528d2f2becedd77ffc29cccc2ed4c1885";
        let uppercase = "BD5E634DDE75FEFCA1BA88E16364347528D2F2BECEDD77FFC29CCCC2ED4C1885";
        assert!(sha256_hex_matches(lowercase, uppercase));
        assert!(sha256_hex_matches(uppercase, lowercase));
        assert!(!sha256_hex_matches(lowercase, "BD5E634DDE75FEFCA1BA88E16364347528D2F2BECEDD77FFC29CCCC2ED4C1884"));
    }

    #[test]
    fn bootstrap_member_manifest_must_match_all_five_fixed_members() {
        let mut pin=json!({"read_only_inputs":{"members":[
            {"name":"scrdrv._bp","bytes":DRIVER_BYTES,"sha256":DRIVER_SHA256},
            {"name":"scrctrl._bp","bytes":SCRCTRL_BYTES,"sha256":SCRCTRL_SHA256},
            {"name":"scrmsg._bp","bytes":SCRMSG_BYTES,"sha256":SCRMSG_SHA256},
            {"name":"scrslct2._bp","bytes":SCRSLCT2_BYTES,"sha256":SCRSLCT2_SHA256},
            {"name":"scrgrp1._bp","bytes":SCRGRP1_BYTES,"sha256":SCRGRP1_SHA256}
        ]}});
        assert!(validate_bootstrap_member_pins(&pin).is_ok());
        pin["read_only_inputs"]["members"][3]["sha256"]=json!("41b9f1600874ddc77f6ee845339857e6f207d1beab82bbf703327fe2c1f3f4f");
        assert!(validate_bootstrap_member_pins(&pin).unwrap_err().contains("scrslct2._bp"));
    }

    #[test]
    fn retained_stdio_frame_preserves_exact_json_and_tjs_artifacts() {
        let payload=json!({"schema":"np-retained-backend-ready/1","ready":1,"notes":"line\nvalue"});
        let payload_text=json_text(&payload).expect("pretty JSON text");
        let binding=tjs_binding("NP_RetainedBackendReady",&payload).expect("TJS binding");
        let frame=json!({
            "transport":"np-retained-session-stdio/1","kind":"ready",
            "json_text":payload_text,"tjs_text":binding,
        });
        let mut bytes=Vec::new();
        emit_transport_line(&mut bytes,&frame).expect("write JSONL frame");
        assert_eq!(bytes.iter().filter(|byte| **byte==b'\n').count(),1,"one physical JSONL line");
        assert_eq!(bytes.last(),Some(&b'\n'));
        let decoded:JsonValue=serde_json::from_slice(&bytes[..bytes.len()-1]).expect("decode frame");
        assert_eq!(decoded["transport"],"np-retained-session-stdio/1");
        assert_eq!(decoded["kind"],"ready");
        assert_eq!(decoded["json_text"],payload_text);
        assert_eq!(decoded["tjs_text"],binding);
        assert_eq!(sha256(decoded["json_text"].as_str().unwrap().as_bytes()),sha256(&json_bytes(&payload).unwrap()));
    }
}
