const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

const pad = (n) => String(n).padStart(2, "0");

// "7 Nov 2026, 13:57"
export function formatDateTime(value) {
	if (!value) return "—";
	const d = value instanceof Date ? value : new Date(value);
	if (Number.isNaN(d.getTime())) return "—";
	return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}, ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function initials(name) {
	return (name || "")
		.split(/\s+/)
		.filter(Boolean)
		.slice(0, 2)
		.map((part) => part[0].toUpperCase())
		.join("");
}

export function byTitle(a, b) {
	return a.title.localeCompare(b.title, undefined, { sensitivity: "base" });
}

// Deep copy of plain data. Works on Vue reactive proxies (structuredClone does not).
export function clone(value) {
	return JSON.parse(JSON.stringify(value));
}
