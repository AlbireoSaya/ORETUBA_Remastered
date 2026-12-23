
# Appended only to the private runner. Sampling starts after reaching a line.
func trial_slot(kind, label):
	var began=Time.get_ticks_usec()
	var answer=p.request_quick_storage(kind)
	answer.us=Time.get_ticks_usec()-began
	mark(label,answer)

func trial():
	await advance_until("s01_02a.sob/line-14")
	trial_slot("save","save")
	await advance_until("s01_02a.sob/line-83",700)
	await frame("beforeSaveLoad")
	trial_slot("load","load")
	await wait_ms(450)
	await frame("load14")
	await advance_until("s01_02a.sob/line-83",700)
	await frame("load83")
	trial_slot("save","save2")
	await advance_until("s01_02a.sob/line-95",400)
	await frame("normal95")
	trial_slot("load","load2")
	await wait_ms(450)
	await frame("load83b")
	await advance_until("s01_02a.sob/line-95",400)
	await frame("load95")
	await log_jump('s01_02a.sob","line-14"')
	await frame("log14")
	await advance_until("s01_02a.sob/line-95",700)
	await frame("log95")
	await flow("OT:s01_02a.sob")
	await frame("flowEntry")
	await advance_until("s01_02a.sob/line-95",750)
	await frame("flow95")
	var start_tick=Time.get_ticks_usec()
	var last_tick=start_tick
	var samples=[]
	for i in 48:
		await RenderingServer.frame_post_draw
		var now=Time.get_ticks_usec()
		samples.append(now-last_tick)
		last_tick=now
	mark("cadence",{"at":step(),"us":samples,"total":last_tick-start_tick})
	await advance_until("s01_02a.sob/line-105",500)
	await frame("further")
