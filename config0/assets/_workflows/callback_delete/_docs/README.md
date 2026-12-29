# Delete Schedules and Resources Workflow

## Description
This workflow manages the deletion of resources and schedules in either parallel or sequential order. It provides options to keep specific resources while deleting others.

## Variables

### Required

| Name | Description | Default |
|------|-------------|---------|
| parallel_ids | Configuration for parallel ids | null |
| sequential_ids | Configuration for sequential ids | null |
| keep_resources | Resources to keep, only when the run_definition names them explicitly | null |

### Optional

| Name | Description | Default |
|------|-------------|---------|
| parallel | Configuration for parallel overide | true |

## Dependencies

### Subworkflows
- [config0-hub:::config0_core::delete_schedules](https://api-app.config0.com/web_api/v1.0/stacks/config0-hub/delete_schedules)
- [config0-hub:::config0_core::delete_resources_by_time](https://api-app.config0.com/web_api/v1.0/stacks/config0-hub/delete_resources_by_time)

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>