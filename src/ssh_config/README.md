# SSH-Config

`SSH-Config` is the core parser module for programmatically managing, parsing, and generating SSH client configuration files. It provides a high-level interface for working with OpenSSH configurations, including support for Host blocks, Include directives, wildcard path expansion, and real-time directive validation.


---

# Features
- `SSH Config Parsing`: Read and parse SSH configuration files with support for nested includes

- `Config Generation`: Build and export SSH configurations dynamically from scratch.

- `Directive Validation`: Validate against both offline and real-time OpenSSH directive lists

- `Host Block Management`: Create, modify, and query host configurations programmatically

- `Regex Querying`: Support for matching host blocks using glob patterns and regular expressions
    - `Glob Patterns`: Use glob patterns to match host blocks (e.g., `host1`, `*.example.com`)
    - `Negated Patterns`: Support negated patterns to exclude specific hosts (e.g., querying `backup.example.come` with `!*.example.com` will not be included in the results)
    - `Keyed Queries`: Query host blocks by specific keys (e.g., `HostName`, `User`, etc.)
        - `Key-Value Queries`: Query host blocks by key-value pairs (e.g., key=`HostName`, value=`github.com`)

- `Wildcard Support`: Handle wildcard paths in Include directives

- `Recursive Processing`: Process nested Include directives with configurable depth.
    - `Depth Control`: Control the depth of recursive processing to avoid infinite loops or excessive resource usage
    - `Reolved Jumps`: Track the number of jumps resolved during parsing, allowing for efficient handling of complex configurations

- `Performance Monitoring`: Track parsing performance with timing utilities

- `Visualization`
    - Generate graphs of ProxyJump relationships
    - View and transform SSH configurations in various formats (JSON, YAML, TOML, HCL, etc.)

- `Comments Support`: Preserve and manage comments in SSH configurations

- `CLI Tool`: Command-line interface support.

- `Structured Data`: Parsed configurations are returned as structured data objects, making it easy to manipulate and query.

- `Config Viewer`: View the parsed data in various types such as:
    - OpenSSH (default)
    - INI
    - YAML
    - TOML
    - HCL
    - DICT
    - JSON
    - XML (NotImplemented yet)
    - Jinja2 (NotImplemented yet)

---

# Core Structure
- `SSHConfigParser`: The main class that holds the serialized data and all methods for parsing, generating, querying, and analyzing SSH configurations.
    - `Parents`
        - `DataAnalyzer`: A utility class for analyzing the parsed SSH configuration data, providing methods to query and manipulate host blocks.
        - `ArgAnalyzer`: A utility class for analyzing the provided arg type to determine if it is a valid path, glob pattern, or a list of paths.
- `DictSerializer`: A custom `dict` class for serializing SSH configurations into a structured dictionary format with support for nested Host blocks and directives.
- `HostBlockKey`: A custom `str` class that represents a key in the SSH configuration, including its path, ID, and name.
- `HostBlocks`: A collection class that manages multiple `HostBlock` instances, providing methods for querying and manipulating host configurations.
- `HostBlock`: Represents a single host block in the SSH configuration.
- `<HostBlock>.profile`: Represents the profile attributes of a host block, including directives like `HostName`, `User`, `Port`, etc.

# Core Components
- `GlobalDirectives`: A utility class that manages global SSH directives, providing methods to validate and retrieve directives.
- `RealTimeDirectives`: A utility class that fetches and validates SSH directives from OpenSSH source.
- `Resolver`: A resolver class that handles Include directives and wildcard paths, ensuring that all host blocks are correctly processed and included in the final configuration.
- `SSHConfigBuilder`: A utility class for building SSH configurations from scratch, allowing users to create new host blocks and directives programmatically.
- `SSHConfigWriter`: A utility class for writing SSH configurations to files, supporting various formats like JSON, YAML, TOML, HCL, and XML.
    - In progress to support other formats other than the default OpenSSH format.
- `TimeObject`: A utility class for measuring and reporting the time taken for parsing and processing SSH configurations.
---

# Data Hierarchy

```mermaid
graph TD
    A[SSHConfigParser] --> B[Serialized Config Key]
    A --> C[HostBlocks]

    B --> D[Attributes]
    D --> G[HostBlockKey]

    G --> id,path,key_name,repr_id

    D --> J[GlobalDirectives]
    J --> \w+directives

    C --> E[HostBlock]

    E --> H[HostBlock Attributes]

    H --> K[Host Attributes]
    K --> host,main_host,aliases..

    H --> L[Profile Attributes]
    L --> Port,HostName..
```
----

## Hierarchical Representation
```
SSHConfigParser
├── ConfigKey 1 (path::@hash)
│   ├── path: /path/to/config
│   ├── id: abc123
│   ├── directives: [...]
│   └── HostBlocks
│       ├── HostBlock 1 (global)
│       │   ├── Host: ["*"]
│       │   └── Profile: {directives...}
│       └── HostBlock 2
│           ├── Host: ["host1"]
│           └── Profile: {directives...}
└── ConfigKey 2 (path::@hash)
    └── ... (same structure)

------------------------------------


~/.ssh/config::@f3a7e21
├── path: /home/user/.ssh/config
├── directives: []
├── wildcard_directives: ["~/.ssh/config.d/*"]
└── HostBlocks
    ├── HostBlock (github)
    │   ├── Host: ["github"]
    │   └── Profile:
    │       ├── HostName: github.com
    │       ├── User: git
    │       └── IdentityFile: ~/.ssh/github_rsa
    └── HostBlock (global)
        ├── Host: ["*"]
        └── Profile:
            ├── ForwardAgent: yes
            └── ServerAliveInterval: 60


------------------------------------

# A piece of the serialized dictionary

'config::@f3a7e21': [
    <HostBlock host=['*'] profile={...}>,
    <HostBlock match=['host', '...'] profile={...}>,
    <HostBlock match=['host', '...'] profile={...}>,
    <HostBlock host=['*.prod.aws.*'] profile={...}>,
    <HostBlock host=['*.prod.gcp.*'] profile={...}>,
    <HostBlock host=['dev-*.example.com', '...'] profile={...}>
]
```

---


# Models

## DictSerializer

### Overview
`DictSerializer` is an enhanced dictionary subclass which is used to manage SSH configurations in a dictionary-like format, allowing for easy access and manipulation of host blocks.

### Key-Features
- The `DictSerializer` class provides a structured way to represent SSH configurations, allowing for easy access and manipulation of host blocks and their attributes.
- Keys are normalized and wrapped using the HostBlockKey class, which embeds a unique hash and path metadata.
- Enables direct querying, filtering, and deep manipulation of HostBlock objects using hostnames or key hashes.
- Any method that requires a key to be speicifed can use the keys unique identifier instead. (.pop, .get, __getitem__, etc)

### Methods
- `max()`: Returns the highest number of `HostBlock` entries found in any serialized key.
- `new()`: Returns a new instance of `DictSerializer`.
- `is_serialized(__dict)`: Checks if the provided dictionary is an instance of `DictSerializer`.
- `convert_key(key)`: Converts a raw key into a `HostBlockKey` instance.
- `create_hostblock(raw_host_block)`:  Converts a raw host block into a structured `HostBlock` instance.
- `deepcopy()`: Returns a deep copy of the `DictSerializer` instance.
- `original_dict`: Retrieves the original dictionary used prior to serialization.
- `get_key(key)`: Fetches a serialized key (e.g. config::@f3a7e21) from the internal dictionary.
- `find_key(key, check_key_only=False)`: Searches for a key in the serialized data, optionally skipping value checks.
- `find_value(hostblock_host, main_key=None)`: Locates a specific `HostBlock` based on a hostname. Optionally filter by a specific key (e.g., a config file).
- `serialize_data(data)`: Converts raw SSH configuration data into a fully structured `DictSerializer` instance.


### Usage
```python
from sshm_py import SSHConfigParser

# Load and parse an SSH configuration file (default: ~/.ssh/config)
parser = SSHConfigParser()

# Access the parsed and serialized data.
# Note: All DictSerializer methods and attributes are accessible via parser.data
# But can still be accessed through the parser directly (parser.<get_key>)
data = parser.data

# Example 1: Retrieve a specific key (config file block) using its hash identifier.
config = data.get_key('::@hash')
# Returns a HostBlockKey instance
# Output: 'config::@f3a7e21jije9ewk02e39e3k3eji3'

# Example 2: Locate a HostBlock using a known host (e.g., domain or alias).
# You can optionally specify the config file key to narrow down the search.
host_block = data.find_value('github.com', main_key='::@abc1234')
# Returns a HostBlock instance
# Output: <HostBlock host=['github.com'] profile={...}>


# More Examples
# Access by full hashed key
print(data['config::@abc1234'])  # List of HostBlock instances from this file

# Access by hashed ID only
print(data['::@abc1234'])  # Works without file name prefix


# Query all hosts under a specific file
for block in data.find_value('::@8f2c1a9'):
    print(block.hosts, block.profile)


# Find all blocks matching a specific host name (across all configs)
print(data.find_value('github.com'))

# Remove a config group by hash ID (if needed for filtering/replacing)
data.pop('::@abc1234')

# Shallow copy for temporary manipulations
temp_copy = data.deepcopy()

# Merge or extend blocks from one config into another
temp_copy['config::@abc1234'].extend(data['included::@def5678'])

# Iterate all keys and identify their origin
for key in data:
    print(key.path, key.id, key.key_name)

# You can also perform host-focused slicing or filtering:
matches = [hb for key in data for hb in data[key] if 'bastion' in hb.hosts]
```

---

## `HostBlockKey`

### Overview

`HostBlockKey` is an enhanced string subclass that uniquely identifies a configuration source (e.g., a file path or included fragment) using a consistent `key@<hash>` format. It's used as the **normalized key** in the `DictSerializer` data structure and plays a crucial role in tracking the origin and scope of each `HostBlock`.

- **Unique File Identity**: Prevents collisions across included configs by generating short, deterministic hash-based keys.
- **Safe as Dict Keys**: Works naturally as a key in dictionaries, sets, or hash maps.
- **Directive-Centric Parsing**: Automatically integrates with `GlobalDirectives` to expose top-level configuration behaviors.

---
### Key Attributes & Methods

| Attribute             | Description                                                  |
| --------------------- | ------------------------------------------------------------ |
| `path`                | Absolute path to the SSH config file this key refers to.     |
| `id`                  | Full HashID (or truncated version) of the config path.       |
| `key_name`            | Canonical identifier in the form `config@<hash>`.            |
| `repr_id`             | Shortened key name for display/logging.                      |
| `directives`          | List of top-level global directives parsed from the config.  |
| `wildcard_directives` | Wildcard directives found in the parsed config.              |
| `broken_directives`   | Global directives that failed validation or parsing.         |
| `all_directives`      | Aggregation of all detected global directives.               |
| `has_directives`      | Boolean indicating whether any global directives were found. |
| `num_directives`      | Total number of valid directives parsed.                     |
| `asdict`              | Returns a dictionary of all attributes.                      |

---

### Usage

```python
from sshm_py import SSHConfigParser

# Load and parse the config(s)
parser = SSHConfigParser()
data = parser.data

# Fetch a config key by its unique identifier
config_key = data.get_key("::@dfk2941")

# Explore attributes
print(config_key.path)                 # Full path to file
print(config_key.id)                   # Unique Hash ID
print(config_key.key_name)             # Normalized key with its full ID: config@dfk2941...
print(config_key.repr_id)              # Shortened version: config@dfk2941
print(config_key.directives)           # Parsed top-level config directives
print(config_key.wildcard_directives)  # Only wildcarded directives
print(config_key.broken_directives)    # Directives that failed validation

# Use in set/dict operations
hostblock_map = {config_key: data[config_key]}

# Filter keys with wildcard support
all_keys_with_wildcards = [
    key for key in data if key.wildcard_directives
]
```

---

## `HostBlocks`

### Overview

`HostBlocks` is a specialized container class that extends Python’s built-in `list`, designed to manage a collection of structured `HostBlock` objects. It enforces immutability by default and provides intelligent methods for host resolution, validation, and filtering.

Used internally by the SSH config parser to group and manage host definitions under a single key (i.e., config file or included fragment), this class ensures that only valid and fully parsed `HostBlock` instances are stored.

---

### Key Features

- **Immutable by Default**: Prevents accidental modification after parsing. Can be unlocked temporarily for safe updates.
- **Host-Aware Matching**: Provides `get_host()` and `has_host()` to intelligently resolve hosts (with optional `fnmatch` matching).
- **Profile-Aware Filtering**: Can search for host blocks by internal profile keys and values (e.g., `User`, `HostName`).
- **Auto-Coercion**: Ensures any appended/inserted item is validated and converted into a proper `HostBlock`.
- **Custom Exception Handling**: Raises `ImmutableException` if mutation is attempted while locked.

---

### Methods & Properties

| Method / Property                         | Description                                                                 |
| ----------------------------------------- | --------------------------------------------------------------------------- |
| `append(item)`                            | Adds a new `HostBlock` to the collection (only if unlocked).                |
| `extend(iterable)`                        | Extends the collection with multiple `HostBlock` instances.                 |
| `insert(index, item)`                     | Inserts a `HostBlock` at a specific index.                                  |
| `get_host(host, use_fn_matcher=True)`     | Returns the first matching `HostBlock` by host name (supports wildcards).   |
| `has_host(host, use_fn_matcher=True)`     | Returns `True` if a matching host exists.                                   |
| `find_hostblock(key="", value="")`        | Finds a host block with a specific profile directive (e.g., `User='root'`). |
| `has_hostblock(key="", value="")`         | Returns `True` if such a `HostBlock` exists.                                |
| `is_locked`                               | Returns `True` if the collection is locked (default).                       |
| `lock`                                    | Locks the collection (prevents mutation).                                   |
| `unlock`                                  | Unlocks the collection (enables mutation).                                  |
| `__repr__(as_config_lines=True)`          | Returns the config-formatted string representation of all `HostBlock`s.     |

---

### Usage

```python
from sshm_py import SSHConfigParser

parser = SSHConfigParser()
data = parser.data

# Access HostBlocks from a config key
blocks = data.get_key('::@abc123')
hostblocks = data[blocks]  # HostBlocks instance

# Check immutability
print(hostblocks.immutable)  # True

# Unlock to modify
hostblocks.unlock

# Append a new host block
hostblocks.append({
        "Host": "my-server",
        "User": "admin",
        "HostName": "192.168.1.5"
    },
    {
        "Host": "my-second-server",
        "User": "admin2",
        "HostName": "192.168.1.50"
    },
    Host="second-host", User="dev1"

)

# Same applies for `extend` but *args has to within an iterable (list/tuple)
hostblocks.extend([{
        "Host": "my-server",
        "User": "admin",
        "HostName": "192.168.1.5"
    },
    {
        "Host": "my-second-server",
        "User": "admin2",
        "HostName": "192.168.1.50"
    }],
    Host="second-host", User="dev1"
)

# Lock again to protect config structure
hostblocks.lock

# Check if a host exists
print(hostblocks.has_host("my-server"))  # True

# Match using glob-style hostnames
print(hostblocks.get_host("bastion-*"))

# Query all config files that contains a specific host and/or value
matches = [config for config, hostblocks in data.items() if hostblocks.has_host("*.example.com")]


# Find host block by directive (e.g., User=root)
#   - If only a key is specified, it will find all hostblocks with a directive of 'User'
#   - Same goes for value, if only a value is specific, it will return all hosts that contains a directive with the value specified

matches = [config for config, hostblocks in data.items() if hostblocks.find_hostblock(key="User", value="root")]
```

---


## `HostBlock`

The `HostBlock` class encapsulates the data and logic of a single SSH host block. It is responsible for storing and manipulating both `Host` and `Match` blocks from SSH configuration files.

Each instance of `HostBlock` provides structured access to the main host pattern, aliases, negated patterns, and all associated directives (stored in the `profile`). It supports various serialization formats, query methods, and utility operations that make it a powerful core component in your configuration system.

---

### Features

- Supports both `Host` and `Match` block types.
- Handles host aliases, negations (`!host`), and wildcards (`*`).
- Automatically extracts the **main host**, **aliases**, and **profile**.
- Provides query, matching, and comparison logic for advanced introspection.
- Can serialize to:
  - OpenSSH (default)
  - INI
  - YAML
  - TOML
  - HCL
  - DICT
  - JSON

---

### Attributes

| Attribute         | Type   | Description                                                                    |
| ----------------- | ------ | ------------------------------------------------------------------------------ |
| `main_host`       | `str`  | The primary host defined in the block (`Host foo`, `Host *.domain.com`, etc.). |
| `host`            | `list` | All host patterns in the block, including aliases and negations.               |
| `aliases`         | `list` | Any host patterns after the first, excluding negations.                        |
| `negate`          | `list` | Host patterns prefixed with `!`, indicating exclusions.                        |
| `profile`         | `dict` | Parsed SSH directives under this host block (e.g., `User`, `HostName`).        |
| `is_global_block` | `bool` | `True` if the block applies to all hosts (`Host *`).                           |
| `is_match_block`  | `bool` | `True` if the block is a `Match` block.                                        |

---

### Methods

| Method                                              | Description                                         |
| --------------------------------------------------- | --------------------------------------------------- |
| `get(key, default=None)`                            | Retrieve a profile attribute.                       |
| `update_profile(k, v)`                              | Add or update a directive.                          |
| `pop_profile(k)`                                    | Remove a directive from the profile.                |
| `add_alias(alias)`                                  | Add a new alias to the host.                        |
| `valid_host(host)`                                  | Check if a host string matches this block.          |
| `valid_match_host(host)`                            | Check if a `Match` block applies to a host.         |
| `check_profile_attrs(...)`                          | Flexible key-value matching in profile attributes.  |
| `to_config()`                                       | Serialize to native SSH config format.              |
| `to_yaml()` / `to_ini()` / `to_toml()` / `to_hcl()` | Serialize to alternative formats.                   |
| `to_dict()`                                         | Return a raw dictionary version of the host block.  |
| `to_json()`                                         | Return a json serialized version of the host block. |

---

### Usage

```python
from sshm_py.models import HostBlock

# Raw SSH host block
raw_host_block = {
    'Host': ['*.example.com', 'git-server', '!backup.example.com'],
    'HostName': '192.168.100.20',
    'User': 'admin',
    'IdentityFile': ['~/.ssh/id_rsa', '~/.ssh/id_ed25519'],
    'Port': '22'
}

hb = HostBlock(raw_host_block)

print(hb.main_host)        # '*.example.com'
print(hb.aliases)          # ['git-server']
print(hb.negate)           # ['!backup.example.com']
print(hb.is_global_block)  # False
print(hb.profile)          # {'HostName': '192.168.100.20', ...}

# Convert to SSH config format
print("\n".join(hb.to_config()))

# Serialize to other formats
print("\n".join(hb.to_yaml()))
print(hb.to_toml())
```

---

### Advanced Use Case: Pattern Matching

```python
hb.valid_host("git-server")               # True
hb.valid_host("backup.example.com")       # False (negated)
hb.valid_host("api.example.com")          # True (matches wildcard)

hb.check_profile_attrs(key="User", value="admin")  # True
```

---

### Notes

* The `Host` or `Match` key is **required** in any raw dictionary passed to the constructor.
* Host patterns are validated and normalized automatically.
* All profiles are dynamically attached as attributes for direct access.

---

# SSH-Config Files

### Overview
`SSHConfigParser` is designed to parse real-world **~/.ssh/config** files, including complex patterns, wildcard hosts, include directives, and inline comments. While highly flexible, it has specific parsing behaviors you should be aware of.


### Global `Host *` Blocks
If your SSH config contains multiple `Host *` blocks, `SSHConfigParser` will only retain the most recently encountered one. This mirrors common real-world configurations, where the last `Host *` block is typically used to override defaults or set fallbacks.


#### Example
```
Host *
    ForwardAgent yes
    TCPKeepAlive yes
    ServerAliveInterval 60
    ServerAliveCountMax 3 
    ControlMaster auto

....

Host *
    # Template fallback for all other connections
    AddressFamily inet
    ConnectionAttempts 3
    GSSAPIAuthentication no
    RekeyLimit 1G 1h
```

- **Only the second Host block will be retained**

----

### Comment Detection
Inline and block comments are partially supported. Specifically:

- Comments directly under a Host block are detected and saved. Inline comments will be ignored.
- Global or free-floating comments (outside any host block) are currently ignored.
- The parser captures comment content, but not exact placement or formatting alignment.


#### Example

```
# ❌ These comments will NOT be detected or saved
# Out-of-block comment


# ❌ Comments under a host block but inline with a key directive will be ignored
Host *
    ForwardAgent yes                        # Forward local SSH agent to remote
    TCPKeepAlive yes                        # Keep connections alive
    ServerAliveInterval 60                  # Send a keepalive every 60 seconds
    ServerAliveCountMax 3                   # Terminate if no response to 3 keepalives
    ControlMaster auto                      # Reuse SSH connection if possible

---

✅ These comments will be detected but exact placements will not be saved.
Host *
    # Forward local SSH agent to remote
    ForwardAgent yes
    TCPKeepAlive yes
    # Keep connections alive
    ServerAliveInterval 60
    # Send a keepalive every 60 seconds
    ServerAliveCountMax 3
    # Terminate if no response to 3 keepalives
    ControlMaster auto
    # Reuse SSH connection if possible
```


### Include Directives
`SSHConfigParser` supports parsing **Include** and **IncludeOptional** directives, including advanced path resolution.

The parser will:
```
- Detect and preserve include directives.
- Extract and optionally serialize dynamic paths (e.g., with environment variables or wildcards).
- Recognize multiple path formats: absolute, relative, ~, $VAR, ${VAR}, and globs (*).
```


#### Example
```
# Absolute path with glob to include system-wide shared configs
Include /etc/ssh/ssh_config.d/*.conf

# Home directory using tilde expansion
Include ~/.ssh/config.d/shared.conf

# Single environment variable using $VAR (works if preprocessed by shell)
Include $HOME/.ssh/includes/work.conf

# Single environment variable using ${VAR} syntax (safe for scripting)
Include ${HOME}/.ssh/includes/test-servers.conf

# Multiple environment variables in the path
Include ${HOME}/.ssh/${USER}/configs/${ENV}/servers.conf

# Another example with multiple $VAR in the path using wildcards
Include $HOME/.ssh/$USER/$ENV/devops/*.conf

# Globbing with username pattern — optional per-user files
Include ~/.ssh/custom/${USER}_*.conf

# Relative path from current directory
Include *config_files


- NOTE: Environment variables like $HOME or ${USER} are not expanded by OpenSSH itself, but SSHConfigParser will attempt to capture them in their original form for inspection or preprocessing.
```


# SSH-Config Parsing
### Overview
`SSHConfigParser` supports parsing a wide variety of SSH config input types in both structured and dynamic environments.

While the parser is designed to handle multiple formats in a unified way (arguably overkill for simpler use cases), this flexibility allows it to handle everything from raw strings to deeply nested file structures, including wildcard paths and iterable collections. So far, all tested formats behave as expected.

The parser accepts any of the following types:

- **A valid file path**

  - If the file exists, it is parsed normally.
  - If the file is missing and `include_empty=True`, the parser will treat it as a **raw string** and pass it to the internal text parser.

- **A wildcard (glob) path**

  - Examples: `/configs/*.ssh`, `~/.ssh/includes/*.conf`
  - All matching files will be parsed in sequence.

- **An iterable of multiple values**

  - Can include a mix of:

    - Valid file paths
    - Wildcard paths
    - Raw string inputs
  - Useful for dynamically building config sets or aggregating multiple sources.


## Arguments

```python
SSHConfigParser(
    fp_or_text="",
    *,
    repr_summary: bool = False,
    include_directives: bool = False,
    include_global_config: bool = False,
    include_empty: bool = False,
    include_recursive: bool = False,
    recursion_depth: int = None,
    use_realtime_directives: bool = False,
    force_map: str = None,
    time_process: bool = False,
    **time_kwargs
)
```
- `fp_or_text` (str, list[str], or Path, optional):
    - A file path (supports wildcards and environment variables).
    - Raw SSH config text (if path does not exist and include_empty=True).
    - An iterable of paths, wildcards, or raw config lines.

- `repr_summary` (bool, default False):
Whether printing the parser instance should output a rich summary of the parsed configs.

- `include_directives` (bool, default False):
Whether to parse and include directive values from the config files.

- `include_global_config` (bool, default False):
Include system-wide SSH config files (e.g., /etc/ssh/ssh_config) alongside user configs.

- `include_empty` (bool, default False):
If True, treat missing or empty files as raw text input rather than raising errors.

- `include_recursive` (bool, default False):
Recursively resolve all nested Include directives within the SSH configs.

- `recursion_depth` (int, optional):
Limit for recursive include depth. None means recurse until completion.

- `use_realtime_directives` (bool, default False):
Enable validation and retrieval of directives from a real-time source (e.g., online OpenSSH directive database).

- `force_map` (str, optional):
If the arugment provided is not being mapped correct, either set `force_map` to `file` or `text`.

- `time_process` (bool, default False):
Enable timing measurements of the parsing process.

- `**time_kwargs` (dict, optional):
Additional parameters for timing control, such as:
    - `warn_after` (float): Seconds before issuing warnings if parsing takes too long.
    - `warn_interval` (float): Interval in seconds between repeated warnings.
    - `timeout` (float): Maximum allowed parsing duration before a timeout error is raised.



---

### Examples

```python
from sshm_py.parser import SSHConfigParser

# Parse a valid single file
SSHConfigParser("~/.ssh/config")

# Parse a non-existent file as raw text (if include_empty is True)
SSHConfigParser("Host *\n\tForwardAgent yes\n\tPort 22")

# Parse wildcard path
SSHConfigParser("~/.ssh/includes/*.conf")

# Parse a list of mixed sources
SSHConfigParser([
    "~/.ssh/config",
    "~/.ssh/includes/*.conf",
    """
    Include ${HOME}/.ssh/config
    Host dev
        HostName 10.10.0.5"
    """
])
```

---

# Repr Summary
## Overview

After parsing is complete, `SSHConfigParser` provides a concise statistical summary of the parsed data using its `__repr__` output. This summary includes a high-level breakdown of:

- ✅ Number of parsed SSH config files
- ✅ Number of unique `Host` blocks
- ✅ Number of empty files
- ✅ Count of directives per type, per file

This representation is particularly useful for:

- ✅ Quick sanity checks
- ✅ Debugging malformed or inconsistent config files
- ✅ Viewing high-level structural differences between configs

### Preview

<img src="src/sshm_py/tests/test_ssh_files/repr_summary.png" alt="Repr-Summary Example" width="500"/>


> This `repr` summary is automatically available on all top-level `DictSerializer` objects returned by the parser.

> Any raw text input will be assigned to the default key `_DEFAULT_SSH_CONFIG` and merged together as one.

---

# SSH-Config Viewer
## Overview
You can view the parsed data in various sorts of types.


### Example
```python

parser = SSHConfigParser()

# OpenSSH `config` style by default
print(parser.config_viewer())
"""
Host dev-server
    HostName dev.internal.company.net
    User devops
    Port 2222
    IdentityFile ~/.ssh/id_ed25519_dev
    ProxyJump bastion.company.net
"""

# `ini` style
print(parser.config_viewer("ini"))
"""
[Host dev-server]
HostName = dev.internal.company.net
User = devops
Port = 2222
IdentityFile = ~/.ssh/id_ed25519_dev
ProxyJump = bastion.company.net
"""

# `yaml` style
print(parser.config_viewer("yaml"))
"""
Hosts:
  "dev-server"
    HostName: dev.internal.company.net
    User: devops
    Port: 2222
    IdentityFile: ~/.ssh/id_ed25519_dev
    ProxyJump: bastion.company.net
"""

# `toml` style
print(parser.config_viewer("toml"))
"""
[Host dev-server]
HostName = dev.internal.company.net
User = devops
Port = 2222
IdentityFile = ~/.ssh/id_ed25519_dev
ProxyJump = bastion.company.net
"""

# `hcl` style
print(parser.config_viewer("hcl"))
"""
host "dev-server" {
  HostName = dev.internal.company.net
  User = devops
  Port = 2222
  IdentityFile = ~/.ssh/id_ed25519_dev
  ProxyJump = bastion.company.net
}
"""
```




---
# Inspiration & Acknowledgements
While building this project, I explored and learned from a few existing tools and libraries. They were incredibly helpful as references and stepping stones, and I want to acknowledge them here:

- [Paramiko](https://github.com/paramiko/paramiko)
    - Its internal `ssh_config.py` parser was one of the first sources I looked at. Although limited in scope and not built for full config introspection, it gave me the idea on parsing from various types of formats. E.g, 'from_file', 'from_text', etc.

- [ssh_config](https://pypi.org/project/ssh-config/)
    - This lightweight module (`from ssh_config import SSHConfig`) offered a more Pythonic way to access SSH config entries. I studied how it tokenized lines, handled whitespace, and structured Host blocks.