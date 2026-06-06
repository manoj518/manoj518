# NetApp Troubleshooting Knowledge Base

This runbook is designed for helpdesk and storage administrators who troubleshoot NetApp ONTAP environments. Confirm the ONTAP version, cluster health, node health, and active maintenance windows before making changes.

## Universal triage workflow

1. Define the user impact: affected application, protocol, SVM, volume, LIF, host, and time window.
2. Check cluster health with `cluster show`, `system node show`, `system health status show`, and `event log show -severity ERROR,ALERT,EMERGENCY`.
3. Confirm recent changes: network changes, DNS changes, AD changes, exports, igroups, volume moves, aggregate fullness, firmware, or ONTAP upgrades.
4. Compare a failing path with a known good path from the same client subnet and protocol.
5. Capture evidence before changing configuration: error text, timestamps, client IP, LIF, node, volume, and command output.
6. Escalate to NetApp Support with an AutoSupport bundle when there are repeated node panics, disk shelf faults, unexplained data unavailability, or suspected defects.

## CIFS SMB access denied

Common causes include NTFS permissions, share ACLs, user-to-group membership delay, name mapping, domain controller reachability, Kerberos time skew, and disabled SMB versions.

Triage steps:

- Verify the share exists and is online with `vserver cifs share show`.
- Check the effective share permissions and NTFS permissions for the user or group.
- Confirm the SVM can reach DNS and domain controllers with `vserver services name-service dns check` and domain discovery commands.
- Validate time synchronization between ONTAP, domain controllers, and clients because Kerberos is sensitive to clock skew.
- Review security traces with `vserver security trace create`, reproduce the failure, then inspect `vserver security trace trace-result show`.
- If only some users fail, compare group membership, nested groups, and token size.

Resolution patterns:

- Correct share ACLs and NTFS ACLs using the normal Windows administration workflow.
- Fix DNS, NTP, or domain controller reachability before changing storage permissions.
- Create or correct name mappings if UNIX security style volumes are accessed by SMB users.

## NFS mount or permission problems

Common causes include export policy rules, client IP mismatch, DNS reverse lookup issues, root squash, UNIX permissions, security style mismatch, and firewall restrictions.

Triage steps:

- Confirm the export policy on the volume or qtree with `volume show -fields policy` and `vserver export-policy rule show`.
- Confirm the client IP matches an export rule, including netgroups and CIDR ranges.
- Check whether the rule allows the requested protocol and authentication flavor, such as `sys`, `krb5`, `krb5i`, or `krb5p`.
- Validate UNIX ownership and mode bits from a client that can mount successfully.
- Test the data LIF path from the client subnet and confirm the LIF is on an appropriate node and port.
- For root access issues, review `superuser` settings and root squash behavior in the export rule.

Resolution patterns:

- Add or correct export rules for the client subnet and authentication method.
- Fix DNS or netgroup resolution if export matching depends on hostnames or netgroups.
- Align volume security style and permissions with the protocol access pattern.

## NFS latency or slow file access

Common causes include network packet loss, overloaded nodes, hot volumes, small random I/O, DNS lookup delays, hard mount retry behavior, and client-side locking delays.

Triage steps:

- Scope the issue by client, subnet, SVM, LIF, volume, aggregate, and time window.
- Compare latency from ONTAP counters with host observations. Start with `statistics show`, `qos statistics volume latency show`, and `qos statistics workload latency show`.
- Check network errors on physical and logical ports with `network port show`, `network interface show`, and switch counters.
- Confirm clients mount through data LIFs that can serve the volume efficiently.
- Review volume fullness, aggregate fullness, snapshots, and QoS limits.
- Check whether DNS or LDAP lookups are slow for identity resolution.

Resolution patterns:

- Correct packet loss, duplex, MTU, VLAN, or switch issues first.
- Move LIFs or volumes only after confirming the bottleneck is node locality or resource pressure.
- Adjust QoS policies if workloads are intentionally or accidentally throttled.

## LUN not visible to host

Common causes include missing igroup initiators, incorrect host OS type, unmapped LUN, wrong LUN ID, zoning issues, iSCSI session failures, ALUA multipath configuration, and host rescan gaps.

Triage steps:

- Confirm the LUN exists and is online with `lun show`.
- Confirm mapping with `lun mapping show` and check the igroup with `igroup show`.
- Verify the host initiator IQN or WWPN is present in the igroup and belongs to the correct SVM.
- For Fibre Channel, validate switch zoning and target LIF login visibility.
- For iSCSI, confirm portal reachability, discovery, CHAP settings, and active sessions.
- Rescan the host bus and check multipath tools on the host.

Resolution patterns:

- Add the correct initiator to the igroup and map the LUN with the intended LUN ID.
- Fix zoning, iSCSI routing, or CHAP mismatch before recreating LUNs.
- Use the correct igroup OS type for supported host multipath behavior.

## SnapMirror replication failures

Common causes include broken cluster or SVM peering, network reachability, DNS failures, certificate or authentication changes, destination volume state, snapshot retention conflicts, and schedule overlap.

Triage steps:

- Check relationship status with `snapmirror show -fields status,healthy,unhealthy-reason,lag-time,last-transfer-error`.
- Confirm cluster peer and SVM peer health with `cluster peer show` and `vserver peer show`.
- Validate intercluster LIF reachability and routing between source and destination clusters.
- Review job failures with `job show` and event logs around the transfer time.
- Confirm the destination volume is a data-protection volume and has enough space.
- Check whether required snapshots exist on the source and whether retention policies are deleting them too quickly.

Resolution patterns:

- Repair peer connectivity or authentication before reinitializing a relationship.
- Resume or update the relationship after fixing the root cause.
- Reinitialize only when the relationship is unrecoverable and change control approves the operation.

## Volume or aggregate full

Common causes include unexpected snapshot growth, thin provisioning overcommit, disabled autogrow, high churn workloads, deduplication schedule changes, and insufficient aggregate capacity.

Triage steps:

- Check used capacity with `volume show`, `volume show-space`, `df`, and `storage aggregate show`.
- Review Snapshot Reserve and snapshot consumption with `snapshot show` and `volume show-space`.
- Check autogrow settings with `volume autosize show`.
- Identify fast-growing volumes and workloads with capacity reports and event logs.
- Confirm whether the aggregate has enough free space for volume growth.

Resolution patterns:

- Delete only approved snapshots or increase snapshot reserve according to retention requirements.
- Enable or adjust autogrow when aggregate capacity and policy allow it.
- Move volumes or add capacity if the aggregate is the limiting resource.

## Snapshot restore questions

Before restoring data, identify the restore scope, application consistency requirements, and whether users are still writing to the affected path.

Triage steps:

- List snapshots with `snapshot show -vserver <svm> -volume <volume>`.
- Prefer file-level restore when only a small set of files is affected.
- Use volume-level restore only when the business accepts rolling back the entire volume to the snapshot point.
- For databases and application data, coordinate with application owners to avoid crash-consistency surprises.

Resolution patterns:

- Use copy-out or single-file restore for accidental deletion.
- Take a current snapshot before large restore operations when space allows.
- Document the selected snapshot, restore target, approver, and validation result.

## Network LIF down or unreachable

Common causes include down physical ports, incorrect broadcast domain, VLAN mismatch, wrong failover group, IP conflict, routing gaps, firewall rules, and switch configuration errors.

Triage steps:

- Check LIF status with `network interface show` and port status with `network port show`.
- Confirm the LIF home node, home port, current node, current port, failover policy, and failover group.
- Validate VLAN tagging and broadcast domain membership.
- Ping from ONTAP and from clients where allowed.
- Check route tables with `network route show`.
- Review switch port channel, MTU, VLAN trunk, and spanning tree state.

Resolution patterns:

- Bring up or repair the physical path before migrating LIFs repeatedly.
- Correct broadcast domain, VLAN, failover group, and routing configuration.
- Move a LIF to a healthy compatible port for temporary restoration of service.

## Performance escalation data to collect

Collect data before remediation when the issue is intermittent or recurring.

Useful evidence:

- Problem statement with start time, end time, timezone, application, host, SVM, volume, and protocol.
- ONTAP event logs and EMS messages from the affected time window.
- QoS latency, IOPS, and throughput for volumes and workloads.
- Node CPU, disk utilization, network errors, and aggregate fullness.
- Client-side latency, mount options, multipath output, and application logs.
- AutoSupport reference if opening a NetApp case.

## Safety notes

- Do not delete snapshots, break SnapMirror, reinitialize replication, resize critical volumes, or change export and share permissions without approval.
- Validate commands against the exact ONTAP version and operational policy.
- Prefer reversible fixes and evidence collection before disruptive actions.
