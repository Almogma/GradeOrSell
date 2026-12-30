/* Shows notifications while the application is closed. It stores nothing and sees no requests. */

self.addEventListener("push", (event) => {
  const { title, body, url } = event.data.json();
  event.waitUntil(
    self.registration.showNotification(title, {
      body,
      icon: "/icons/192-v2.png",
      badge: "/icons/badge.png",
      dir: "auto",
      data: { url },
    }),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const target = new URL(event.notification.data.url, self.location.origin);
  if (target.origin !== self.location.origin) return;
  event.waitUntil(open(target.href));
});

async function open(url) {
  const windows = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
  const [first] = windows;
  if (!first) return self.clients.openWindow(url);
  await first.focus();
  // A window that this worker does not control cannot be sent elsewhere by it.
  return first.navigate(url).catch(() => self.clients.openWindow(url));
}
