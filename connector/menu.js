chrome.runtime.onInstalled.addListener(() =>
  chrome.contextMenus.create({
    id: "quota",
    title: "把选中的剩余额度导入 Kanban",
    contexts: ["selection"],
    documentUrlPatterns: ["https://*/*"],
  }),
);
chrome.contextMenus.onClicked.addListener((info) => {
  const match = info.selectionText
    ?.trim()
    .match(/^(\d{1,10}(?:\.\d{1,6})?)\s*%?$/);
  if (info.menuItemId === "quota" && match)
    chrome.tabs.create({
      url: "https://kanban.zhipinerp.com/#quota=" + match[1],
    });
});
