"""Print one unsigned request. No file writes or operational effect."""
import argparse
import json
from controller import t

if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job",choices=t.KNOWN)
    print(json.dumps(t.draft(parser.parse_args().job),indent=2))

