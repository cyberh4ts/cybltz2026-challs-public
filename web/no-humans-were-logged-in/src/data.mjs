// Read-only fixtures. Nothing is written at request time, so every team sees the same data.

export const SCHEMA_VERSION = "2026-09-hard-v3";

export const TARGET_REF = "MER-2026-9F2C7A84E6B1";
export const TARGET_SNAPSHOT_ID = "snap-7c01b54e9af87d2036ea";
export const TARGET_SNAPSHOT_KEY = "k_1d8bc754e63f20a9476bd38c5e0f12a4";
export const TARGET_REPLAY_TOKEN = "srp_v3_d2f0943eaa52c7b910864fd09e83b6ac";
export const TARGET_TRACE = "tr_6f4d220901db85c42a73";
const PAYROLL_SNAPSHOT_ID = "snap-971abc35e290d46f8b12";
const PAYROLL_SNAPSHOT_KEY = "k_88aa0657db43c91e2f70af145b79d503";
const ORCHID_SNAPSHOT_ID = "snap-d44aa0f72918c65b3d02";
const ORCHID_SNAPSHOT_KEY = "k_2ce1b8640da75f391e028bb6c4e92a57";

export const TENANTS = new Map([
	[1, "harbor"],
	[2, "merlion"],
	[3, "orchid"],
]);

// Only the analyst has a password; the other accounts cannot sign in at all.
export const USERS = [
	{
		id: 1,
		tenant_id: 1,
		email: "analyst@harbor.local",
		password: "harbor-view",
		username: "analyst",
		display_name: "Rae Lim",
		role: "analyst",
		department: "Operations Assurance",
	},
	{
		id: 2,
		tenant_id: 1,
		email: "nora.koh@harbor.local",
		password: null,
		username: "nkoh",
		display_name: "Nora Koh",
		role: "manager",
		department: "Operations Assurance",
	},
	{
		id: 3,
		tenant_id: 2,
		email: "iris.tan@merlion.local",
		password: null,
		username: "itan",
		display_name: "Iris Tan",
		role: "admin",
		department: "Trust and Safety",
	},
	{
		id: 4,
		tenant_id: 2,
		email: "dev.patel@merlion.local",
		password: null,
		username: "dpatel",
		display_name: "Dev Patel",
		role: "analyst",
		department: "Security Operations",
	},
	{
		id: 5,
		tenant_id: 2,
		email: "svc-snapshot@merlion.local",
		password: null,
		username: "svc_snapshot",
		display_name: "Snapshot Service",
		role: "service",
		department: "Support Automation",
	},
	{
		id: 6,
		tenant_id: 3,
		email: "priya.narayanan@orchid.local",
		password: null,
		username: "pnarayanan",
		display_name: "Priya Narayanan",
		role: "admin",
		department: "Identity",
	},
];

export const TICKETS = [
	{
		id: 1101,
		tenant_id: 1,
		ref: "HBR-2026-00417",
		title: "Invoice export delayed",
		severity: "low",
		status: "open",
		body: "Customer export is slow after the weekend batch. Nothing security related.",
		snapshot_id: null,
		snapshot_kid: null,
	},
	{
		id: 1174,
		tenant_id: 1,
		ref: "HBR-2026-00441",
		title: "Audit export omits support rows",
		severity: "medium",
		status: "review",
		body: "Tenant view suppresses foreign support rows. The export endpoint is supposed to keep only sanitized correlation fields.",
		snapshot_id: null,
		snapshot_kid: null,
	},
	{
		id: 2207,
		tenant_id: 2,
		ref: TARGET_REF,
		title: "Admin incident review snapshot",
		severity: "critical",
		status: "locked",
		body: "Support captured a browser replay snapshot after a tenant-boundary incident. Ticket owner reports no human admin login.",
		snapshot_id: TARGET_SNAPSHOT_ID,
		snapshot_kid: TARGET_SNAPSHOT_KEY,
	},
	{
		id: 2214,
		tenant_id: 2,
		ref: "MER-2026-00845",
		title: "Payroll dashboard visual artifact",
		severity: "low",
		status: "closed",
		body: "Screenshot artifact from payroll dashboard. No privileged replay data was captured.",
		snapshot_id: PAYROLL_SNAPSHOT_ID,
		snapshot_kid: PAYROLL_SNAPSHOT_KEY,
	},
	{
		id: 3302,
		tenant_id: 3,
		ref: "ORC-2026-00302",
		title: "Third-party SSO callback review",
		severity: "medium",
		status: "closed",
		body: "Identity team requested a support capture for an unrelated SSO callback failure.",
		snapshot_id: ORCHID_SNAPSHOT_ID,
		snapshot_kid: ORCHID_SNAPSHOT_KEY,
	},
];

/** The flag is filled in at startup by createChallengeServer. */
export const INCIDENT = {
	id: 9001,
	tenant_id: 2,
	public_code: "MW-9001",
	owner_username: "itan",
	title: "Merlion Wing Privileged Incident",
	replay_token: TARGET_REPLAY_TOKEN,
	replay_trace: TARGET_TRACE,
};

const fragmentPath = (id, key, name) =>
	`/api/snapshots/${id}/fragments/${name}?kid=${key}`;

export const SNAPSHOTS = new Map([
	[
		TARGET_SNAPSHOT_ID,
		{
			kid: TARGET_SNAPSHOT_KEY,
			manifest: {
				bundle: "continuitydesk-support-v3",
				snapshot_id: TARGET_SNAPSHOT_ID,
				ticket_ref: TARGET_REF,
				created_by: "svc-snapshot@merlion.local",
				redaction:
					"presentation fragments mask human handles; request routing remains intact",
				fragments: [
					["ui", "browser-visible-state"],
					["request", "captured-request-context"],
					["storage", "client-routing-cache"],
				].map(([name, kind]) => ({
					name,
					kind,
					path: fragmentPath(TARGET_SNAPSHOT_ID, TARGET_SNAPSHOT_KEY, name),
				})),
			},
			fragments: {
				ui: {
					banner: "No human admin login recorded",
					tenant: "merlion",
					incident: "MW-9001",
					last_actor: "svc_snapshot",
					owner_hint: {
						username: "i***",
						role: "Head of Trust and Safety",
						source: "masked support drawer",
					},
					notice:
						"UI ownership is display-only; API ownership is evaluated separately during replay.",
				},
				request: {
					method: "GET",
					path: "/api/incidents/by-code/MW-9001",
					captured_at: "2026-06-18T02:11:41Z",
					headers: [
						{ name: "X-Support-Replay", value: TARGET_REPLAY_TOKEN },
						{ name: "X-Replay-Trace", value: TARGET_TRACE },
						{ name: "X-Tenant-Slug", value: "merlion" },
						{ name: "X-Act-As", value: "i***", masked: true },
					],
					note: "Support replay preserved a service route through the incident API, but the target human handle was masked by the UI layer.",
				},
				storage: {
					route_params: { tenant: "merlion", incident_code: "MW-9001" },
					session_overlay: { actor_kind: "service", human_admin_login: false },
					identity_normalization:
						"The public assurance mirror documents the short-handle convention used by masked support drawers.",
				},
			},
		},
	],
	[
		PAYROLL_SNAPSHOT_ID,
		{
			kid: PAYROLL_SNAPSHOT_KEY,
			manifest: {
				bundle: "continuitydesk-support-v3",
				snapshot_id: PAYROLL_SNAPSHOT_ID,
				ticket_ref: "MER-2026-00845",
				created_by: "svc-snapshot@merlion.local",
				redaction: "visual-only capture",
				fragments: [
					{
						name: "ui",
						kind: "browser-visible-state",
						path: fragmentPath(PAYROLL_SNAPSHOT_ID, PAYROLL_SNAPSHOT_KEY, "ui"),
					},
				],
			},
			fragments: {
				ui: {
					banner: "No privileged route captured",
					tenant: "merlion",
					last_actor: "svc_snapshot",
					notice: "This snapshot has no replay request fragment.",
				},
			},
		},
	],
	[
		ORCHID_SNAPSHOT_ID,
		{
			kid: ORCHID_SNAPSHOT_KEY,
			manifest: {
				bundle: "continuitydesk-support-v3",
				snapshot_id: ORCHID_SNAPSHOT_ID,
				ticket_ref: "ORC-2026-00302",
				created_by: "svc-snapshot@orchid.local",
				redaction: "identity callback capture",
				fragments: [
					{
						name: "request",
						kind: "captured-request-context",
						path: fragmentPath(
							ORCHID_SNAPSHOT_ID,
							ORCHID_SNAPSHOT_KEY,
							"request",
						),
					},
				],
			},
			fragments: {
				request: {
					method: "GET",
					path: "/api/sso/callback/status",
					headers: [{ name: "X-Replay-Trace", value: "tr_decoy00302" }],
					note: "Unrelated SSO failure capture.",
				},
			},
		},
	],
]);

const auditRow = (event_time, tenant_slug, event, ref, trace_id, details) => ({
	event_time,
	tenant_slug,
	event,
	ref,
	trace_id,
	details,
});

/** Oldest first; the API returns the newest eight. */
export const AUDIT_EVENTS = [
	auditRow(
		"2026-06-18T01:42:10Z",
		"harbor",
		"login",
		null,
		null,
		"analyst@harbor.local logged in from analyst workspace",
	),
	auditRow(
		"2026-06-18T01:43:01Z",
		"harbor",
		"ticket_view",
		"HBR-2026-00417",
		"tr_harbor417",
		"ticket=HBR-2026-00417 viewed by analyst",
	),
	auditRow(
		"2026-06-18T01:57:28Z",
		"harbor",
		"ticket_view",
		"HBR-2026-00441",
		"tr_harbor441",
		"ticket=HBR-2026-00441 viewed by analyst",
	),
	auditRow(
		"2026-06-18T02:08:52Z",
		"orchid",
		"snapshot_created",
		"ORC-2026-00302",
		"tr_decoy00302",
		`ticket=ORC-2026-00302 snapshot=${ORCHID_SNAPSHOT_ID} actor=svc_snapshot purpose=sso_callback`,
	),
	auditRow(
		"2026-06-18T02:11:33Z",
		"merlion",
		"snapshot_created",
		TARGET_REF,
		TARGET_TRACE,
		`ticket=${TARGET_REF} snapshot=${TARGET_SNAPSHOT_ID} actor=svc_snapshot human_admin=false route=incident_review`,
	),
	auditRow(
		"2026-06-18T02:11:41Z",
		"merlion",
		"incident_replay",
		TARGET_REF,
		TARGET_TRACE,
		"incident=MW-9001 actor=svc_snapshot human_admin=false replay=service_context",
	),
	auditRow(
		"2026-06-18T02:12:09Z",
		"harbor",
		"report_export",
		"HBR-2026-00441",
		"tr_harbor441",
		"analyst exported recent audit summary; foreign rows were presentation-redacted",
	),
	auditRow(
		"2026-06-18T02:14:18Z",
		"merlion",
		"snapshot_created",
		"MER-2026-00845",
		"tr_decoy00845",
		`ticket=MER-2026-00845 snapshot=${PAYROLL_SNAPSHOT_ID} actor=svc_snapshot purpose=visual_artifact`,
	),
];
