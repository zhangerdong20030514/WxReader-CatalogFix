"""Load the production catalog, or bind the identical check to the isolated loopback test origin."""
import json
from conf.Config import Config
from conf.ResMap import ResMap
from helper.Cmm import Cmm


def catalogue_source():
    script = Cmm.readFile(ResMap.js_compact_catalog)
    if not script:
        raise RuntimeError("Missing catalogue resource")
    if Config.CheckOrigin is None:
        return script
    guard = 'location.origin !== "https://weread.qq.com"'
    if script.count(guard) != 1:
        raise RuntimeError("Offline origin check no longer matches the catalogue")
    return script.replace(guard, "location.origin !== " + json.dumps(Config.CheckOrigin), 1)
