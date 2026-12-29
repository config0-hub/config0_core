# Config0 Variable Set Manager

## Description
This workflow allows you to create and manage variable sets in Config0. It handles the creation of environment variables, labels, and arguments that can be used in other workflows and workflows.

## Variables

### Required
| Name | Description | Default |
|------|-------------|---------|
| vars_set_name | Name of the variable set to be created | &nbsp; |
| labels_hash | Resource labels in base64; decoded labels must not be empty | &nbsp; |

### Optional
| Name | Description | Default |
| ---- | ----------- | ------- |
| env_vars_hash | Environment variables in base64 encoded format | 'null' |
| arguments_hash | Arguments in base64 encoded format | 'null' |
| evaluate | Determines whether to evaluate arguments | 'null' |

## Dependencies

### Subworkflows
None

### Execgroups
None

### Scripts
- [external/cli/execute](https://api-app.config0.com/web_api/v1.0/assets/scripts/external/cli/execute)

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, version 3 of the License.
</pre>