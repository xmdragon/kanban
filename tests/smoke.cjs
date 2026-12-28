const { chromium } = require("playwright");
const assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch();
  try {
    const page = await b.newPage({
      ignoreHTTPSErrors: true,
      viewport: { width: 1440, height: 930 },
    });
    page.setDefaultTimeout(4000);
    page.on("pageerror", (e) => console.error(e));
    const click = (name) =>
      page.getByRole("button", { name, exact: true }).first().click();
    const fill = (name, value) =>
      page.getByLabel(name, { exact: true }).fill(value);
    await page.goto("https://localhost:8642");
    await fill("密码", "test-local-first");
    await click("下一步");
    await fill("当前登录密码", "test-local-first");
    await fill("新密码", "test-local-next");
    await click("确认");
    await click("添加资产");
    await page.getByLabel("类型").selectOption("AI 服务");
    await fill("名称", "Claude Pro");
    await fill("剩余额度", "32");
    await fill("总额度", "100");
    await page.getByLabel("分类或服务商").selectOption("会员订阅");
    assert.equal(await page.getByLabel("剩余额度").count(), 0);
    await fill("到期日", "2029-01-01");
    await click("确认");
    await page.getByText("Claude Pro").first().waitFor();
    await click("AI 服务");
    const member = page.locator(".card").filter({ hasText: "Claude Pro" });
    await member.getByText("2029-01-01").waitFor();
    assert.doesNotMatch(await member.innerText(), /剩余|32|%/);
    await page.screenshot({ path: "/tmp/kbd.png" });
    await click("资产管理");
    await click("阿里云 OSS");
    await click("配置只读同步");
    await fill("Bucket 名称", "test-bucket");
    await page.getByText("查看只读 RAM 策略").click();
    await page.getByText(/acs:oss:.*test-bucket/).waitFor();
    await page.keyboard.press("Escape");
    await click("全部");
    await page.getByText("Claude Pro").first().click();
    await click("登记续费并记账");
    await fill("新到期日", "2030-01-01");
    await fill("实付金额", "100");
    await click("确认");
    await click("费用统计");
    await page.getByText("Claude Pro").first().waitFor();
    await click("续费日历");
    await page.getByText("2030-01-01").first().waitFor();
    await click("监控中心");
    await click("服务可用性");
    await click("新建监控");
    await fill("名称", "Example");
    await fill("检测地址 · HTTPS", "https://example.com");
    await click("确认");
    await page.getByText("Example").first().waitFor();
    await click("凭据保险箱");
    await click("创建主密码");
    await fill("独立主密码（至少 12 位）", "local-secret-pass");
    await fill("再次输入主密码", "local-secret-pass");
    await click("确认");
    await click("新建凭据");
    await fill("名称", "test key");
    await page.getByLabel("凭据类型").selectOption("API Key");
    await fill("密码或密钥", "local-private-key");
    await click("确认");
    await page.getByText("test key").first().waitFor();
    await click("锁定");
    await page.getByText("保险箱已锁定").waitFor();
    await click("系统设置");
    await click("绑定 Authenticator");
    const seed = await page.locator("code").innerText();
    const otp = require("child_process")
      .execFileSync("python3", [
        "-c",
        'import pyotp;print(pyotp.TOTP("' + seed + '").now())',
      ])
      .toString()
      .trim();
    await fill("当前登录密码", "test-local-next");
    await fill("Authenticator 动态码", otp);
    await click("确认");
    await page.getByText("解除 Authenticator").waitFor();
    await page.getByText("一次性恢复码").waitFor();
    const recovery = (await page.locator("code").innerText()).split("\n")[0];
    await click("确认");
    await page.setViewportSize({ width: 390, height: 844 });
    await click("概览");
    await page.screenshot({ path: "/tmp/kbm.png" });
    assert(
      await page.evaluate(() => document.documentElement.scrollWidth <= 390),
    );
    await click("系统设置");
    await click("退出登录");
    await fill("密码", "test-local-next");
    await click("下一步");
    await page.getByText("双因素验证").waitFor();
    await fill("Authenticator 动态码", recovery);
    await click("验证并登录");
    await page.getByText("综合概览").waitFor();
    console.log("smoke OK");
  } finally {
    await b.close();
  }
})();
