const UPLOAD_IMAGE =
	"homeall_ecommerce_integration.homeall_ecommerce_integration.page.dsku_mobile_home_set.dsku_mobile_home_set.upload_banner_image";

function serverMessage(json) {
	try {
		const message = JSON.parse(JSON.parse(json._server_messages)[0]).message;
		if (message) return message;
	} catch {
		// No readable server message.
	}
	return __("Image upload failed. Try again.");
}

// Resolves to the public URL of the stored image; throws an Error with a readable message.
export async function uploadImage(file) {
	const body = new FormData();
	body.append("file", file);
	const response = await fetch(`/api/method/${UPLOAD_IMAGE}`, {
		method: "POST",
		credentials: "same-origin",
		headers: { "X-Frappe-CSRF-Token": frappe.csrf_token, Accept: "application/json" },
		body,
	});
	const json = await response.json().catch(() => ({}));
	if (!response.ok || !json.message?.url) throw new Error(serverMessage(json));
	return json.message.url;
}
