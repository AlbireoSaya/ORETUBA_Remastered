extends Node
var folder:=OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var game
var events=[]
var prev=0
var click=0
var latest=""
var done=false
func mark(x):
 events.append([Time.get_ticks_msec(),x])
 var f=FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
 f.store_string(JSON.stringify({"ok":done,"events":events}))
 f.close()
func _enter_tree():
 if OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
  get_tree().quit(10)
  return
 mark("autoload")
 get_tree().node_added.connect(added)
 process_mode=Node.PROCESS_MODE_ALWAYS
func added(n):
 if n.scene_file_path=="res://formal/player.tscn":
  game=n
  mark("enter_player")
  n.ready.connect(func():mark("player_ready"))
 elif n.scene_file_path.ends_with("title_startup.tscn"):
  mark("title")
  n.ready.connect(func():mark("title_ready"))
func _process(_dt):
 var t=Time.get_ticks_msec()
 if t-prev>=90:mark(["gap",t-prev])
 prev=t
 if done:return
 if t>42000 or (click>0 and t-click>9600):
  done=true
  mark("end")
  get_tree().quit()
  return
 if not is_instance_valid(game) or not game.is_node_ready():return
 var u=game._ui
 if not click and game._title_data_initialized and game._available:
  click=t
  if OS.get_environment("BACKEND_CASE")=="off":u.values["skip_seen_movies"]=false
  mark(["begin",u.values.get("skip_seen_movies")])
  game._title.product_selected.emit("main")
  mark("returned")
 if click:
  var s=[game._playing,game._state.get("kind"),game._h12_chapter.visible,game._cinema_skip_sent]
  if game._presentation.movie_active():
   var m=game._presentation._movie
   s.append_array([m._args.get("seen"),m._started,m._args.get("scene"),m._args.get("file"),m._sequence])
  if str(s)!=latest:
   latest=str(s)
   mark(s)
