export function chatLink(url, label) {
  return {
    label: url ? label : 'Team chat is not configured',
    href: url || undefined,
    disabled: !url
  }
}
