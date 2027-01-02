// The tap action of a banner or shortcut item. The server checks the same rules (_build_action).
export const ACTION_FIELDS = ["actionType", "actionUrl", "openIn"];

const LINK_RULES = {
	deeplink: {
		pattern: /^(dsku|homeall):\/\/\S+$/,
		message: () => __("Enter a link that starts with dsku:// or homeall://"),
	},
	web: {
		pattern: /^https:\/\/[^\s/]\S*$/i,
		message: () => __("Enter a link that starts with https://"),
	},
};

// {actionType} or {actionUrl} with the error of that field; empty when the action is valid.
export function actionErrors(item) {
	if (!item.actionType) return { actionType: __("Choose a tap action") };
	const rule = LINK_RULES[item.actionType];
	return rule && !rule.pattern.test(item.actionUrl.trim()) ? { actionUrl: rule.message() } : {};
}
