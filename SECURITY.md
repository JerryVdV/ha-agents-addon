# Security policy

Please report security problems **privately** through GitHub's
[private vulnerability reporting](https://github.com/JerryVdV/ha-agents-addon/security/advisories/new)
for this repository, not in a public issue. Include the version, what an attacker needs
(network position, access to the HA config, ...) and what they gain.

Only the latest release is supported. Fixes are released as a new version; the
CHANGELOG's *Security* sections describe them once a fix is available.

This add-on runs AI agents as root with Supervisor API access by design (see the
README's security notes); reports about that being possible are welcome when an
unintended party can reach it.
