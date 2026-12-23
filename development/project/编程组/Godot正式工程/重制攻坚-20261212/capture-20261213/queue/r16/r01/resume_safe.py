"""Apply the r16.1 background holds before parsing either controller mode."""
if __name__=="__main__":
    import holds
    holds.install()
    raise SystemExit(holds.repairs.main())
