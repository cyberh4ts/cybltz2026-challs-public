# CLI reference

`tess` talks to one controller at a time. Run `tess <command> --help` for every flag.

| Command              | What it does                                                  |
| -------------------- | ------------------------------------------------------------- |
| `tess login <url>`   | Remember which controller to use.                             |
| `tess enrol <node>`  | Register a node and its enrolment secret with the controller. |
| `tess attest <node>` | Run the handshake and get a session for the node.             |
| `tess fleet ls`      | List every node and when it last attested.                    |
| `tess status`        | Show the current session, its role and when it expires.       |
| `tess logout`        | Drop the current session.                                     |

## Exit codes

| Code | Meaning                                                                |
| ---- | ---------------------------------------------------------------------- |
| `0`  | Success.                                                               |
| `2`  | The controller rejected the handshake. Check the node name and secret. |
| `3`  | Could not reach the controller.                                        |
