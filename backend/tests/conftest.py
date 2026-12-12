import os
import tempfile

os.environ["VYBE_DEMO_MODE"] = "1"
os.environ["VYBE_STAGE_DELAY"] = "0"
os.environ["VYBE_DATA_DIR"] = tempfile.mkdtemp(prefix="vybe-test-")
