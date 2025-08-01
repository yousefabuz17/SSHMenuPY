# URL pointing to the authoritative source file for SSH config directives.
# This file is maintained by the OpenSSH project and contains keyword-to-token
# mappings used by the SSH configuration parser.
WEB_DIRECTIVE_URL = (
    "https://raw.githubusercontent.com/openssh/openssh-portable/master/readconf.c"
)


# Directive names to exclude from user-facing output or validation.
# These are structural keywords used to define config block scopes,
# not actual SSH connection parameters.
EXCLUDE_DIRECTIVES = {
    "Include",
    "Match",
    "Host",
    "IgnoreUnknown",
    "SendEnv",
    "SetEnv",
    "BadOption",
    "CanonicalizeFallbackLocal",
    "CanonicalizeMaxDots",
    "CanonicalDomains",
    "CanonicalizePermittedCNAMEs",
    "GlobalKnownHostsFile",
    "VerifyHostKeyDNS",
    "UpdateHostkeys",
    "KnownHostsCommand",
    "RevokedHostKeys",
    "FingerprintHash",
    "LogLevel",
    "LogFacility",
    "LogVerbose",
    "EnableEscapeCommandline",
    "NumberOfPasswordPrompts",
    "Deprecated",
    "Unsupported",
    "Ignore",
    "NoHostAuthenticationForLocalhost",
    "Compression",
    "IPQoS",
    "StreamLocalBindMask",
    "StreamLocalBindUnlink",
}


# Set of all known SSH config directives that can be extracted and validated offline.
# These directives are recognized by OpenSSH and typically reside in host blocks.
# This set is used for:
#   - Static analysis of SSH config files
#   - Validation/linting without relying on OpenSSH binaries
#   - Documentation generation or autocomplete tools
#
# These directives have been derived primarily from the OpenSSH source (readconf.[c|h]) and
# are filtered to exclude structural keywords like 'Host' and 'Match' as defined in EXCLUDE_DIRECTIVES.

OFFLINE_DIRECTIVES = set(
    [
        # Authentication & Identity
        "User",
        "IdentityFile",
        "CertificateFile",
        "AddKeysToAgent",
        "IdentityAgent",
        "PubkeyAuthentication",
        "PasswordAuthentication",
        "KbdInteractiveAuthentication",
        "KbdInteractiveDevices",
        "HostbasedAuthentication",
        "EnableSSHKeysign",
        "IdentitiesOnly",
        "PKCS11Provider",
        "CASignatureAlgorithms",
        "PubkeyAcceptedAlgorithms",
        "HostbasedAcceptedAlgorithms",
        "RequiredRSASize",
        # Host & Connection
        "HostName",
        "Port",
        "HostKeyAlias",
        "AddressFamily",
        "BindAddress",
        "BindInterface",
        # Proxy & Jump Hosts
        "ProxyCommand",
        "ProxyJump",
        "ProxyUseFdpass",
        # Port Forwarding & Tunneling
        "LocalForward",
        "RemoteForward",
        "DynamicForward",
        "PermitRemoteOpen",
        "ExitOnForwardFailure",
        "Tunnel",
        "TunnelDevice",
        # X11 Forwarding
        "ForwardX11",
        "ForwardX11Trusted",
        "ForwardX11Timeout",
        "XAuthLocation",
        # Agent Forwarding
        "ForwardAgent",
        # Control Master
        "ControlMaster",
        "ControlPath",
        "ControlPersist",
        # Environment & Variables
        "LocalCommand",
        "RemoteCommand",
        "PermitLocalCommand",
        # SSH Options & Algorithms
        "Ciphers",
        "Macs",
        "KexAlgorithms",
        "HostKeyAlgorithms",
        "RekeyLimit",
        # Host Key & Known Hosts
        "StrictHostKeyChecking",
        "CheckHostIP",
        "HashKnownHosts",
        "UserKnownHostsFile",
        # Logging & Debugging
        "VisualHostKey",
        "VersionAddendum",
        # Connection & Session Behavior
        "BatchMode",
        "TCPKeepAlive",
        "ServerAliveInterval",
        "ServerAliveCountMax",
        "ConnectionAttempts",
        "ConnectTimeout",
        "EscapeChar",
        "RequestTTY",
        "StdinNull",
        "ForkAfterAuthentication",
        "SessionType",
        "CanonicalizeHostname",
        # GSSAPI
        "GSSAPIAuthentication",
        "GSSAPIDelegateCreds",
        "GssAuthentication",
        "GssDelegateCreds",
        # Misc
        "SecurityKeyProvider",
    ]
)
