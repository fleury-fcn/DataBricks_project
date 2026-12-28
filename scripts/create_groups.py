"""Create the two account groups used in step 13, if they do not exist yet.

Unity Catalog only accepts account groups, not the older workspace groups.
"""

import json
import subprocess

GROUPS_API = "/api/2.0/account/scim/v2/Groups"


def api(method: str, path: str, body: dict | None = None) -> dict:
    command = ["databricks", "api", method, path]
    if body:
        command += ["--json", json.dumps(body)]
    return json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout or "{}")


for name in ("taxi_analysts", "taxi_engineers"):
    found = api("get", f'{GROUPS_API}?filter=displayName%20eq%20"{name}"').get("Resources", [])
    if found:
        print(f"{name}: already there")
    else:
        api("post", GROUPS_API, {"schemas": ["urn:ietf:params:scim:schemas:core:2.0:Group"], "displayName": name})
        print(f"{name}: created")
