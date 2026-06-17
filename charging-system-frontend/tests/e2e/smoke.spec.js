import { expect, test } from '@playwright/test'

test.beforeEach(async ({ request }) => {
  await request.post('http://127.0.0.1:8000/dev/reset')
})

test('driver smoke: loads app, logs in with demo car, and switches tabs', async ({ page }) => {
  await page.goto('/')

  await expect(page.locator('.phone-frame')).toBeVisible()
  await page.locator('.mobile-tabs button').nth(2).click()
  await expect(page.locator('.profile-form')).toBeVisible()

  const inputs = page.locator('.profile-form input')
  await inputs.nth(0).fill('EV-1025')
  await inputs.nth(1).fill('anything')
  await page.locator('.profile-form button[type="submit"]').click()

  await expect(page.locator('.profile-card')).toBeVisible()
  await expect(page.locator('.driver-header')).toContainText('EV-1025')

  await page.locator('.mobile-tabs button').nth(1).click()
  await expect(page.locator('.mobile-card').first()).toBeVisible()
})

test('admin smoke: switches to admin surface and opens main sections', async ({ page }) => {
  await page.goto('/')

  await page.locator('.surface-switch button').nth(1).click()
  await expect(page.locator('.admin-layout')).toBeVisible()
  await expect(page.locator('.admin-sidebar button')).toHaveCount(6)

  await page.locator('.admin-sidebar button').nth(2).click()
  await expect(page.locator('.fault-panel').first()).toBeVisible()

  await page.locator('.admin-sidebar button').nth(4).click()
  await expect(page.locator('.admin-main')).toBeVisible()

  await page.locator('.admin-sidebar button').nth(5).click()
  await expect(page.locator('.admin-main')).toContainText('全部详单记录')
})
