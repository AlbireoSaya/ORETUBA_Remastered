extends "res://ot_transition_clock.gd"
## +109024 ordinary fast path has been additionally raw-audited:
## G915/G914/+117168 input -> +105604 -> H250 immediate exchange.
## Use the existing source-clock immediate event branch; no strip task exists.
func submit(recipe:Dictionary,gates:Dictionary,input:Dictionary)->Dictionary:
 var corrected:=recipe
 if recipe.get("kind")=="strips86" and int(gates.get("g905",0))==0 and (int(gates.get("g914",0))!=0 or int(gates.get("g915",0))!=0 or permits_modifier(input)):
  corrected=recipe.duplicate(true)
  corrected.kind="cross"
 return super.submit(corrected,gates,input)
