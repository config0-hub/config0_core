# Debug

## Description
This workflow pauses its order for debugging. It does not create or publish a worker.
The order timeout is `ttl + 60` seconds, leaving time for the shell to finish.
The single-phase limit is 600 seconds, so `ttl` must not exceed 540 seconds.

## Variables

### Required
| Name | Description | Default |
|------|-------------|---------|
| ttl | Pause duration in seconds | 300 |

## Dependencies

### Subworkflows
None

### Execgroups
None

### Scripts
- Shell command: sleep (added with `workflow.add_external_cmd`)

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>