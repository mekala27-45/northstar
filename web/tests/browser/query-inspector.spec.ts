import { test, expect } from '@playwright/test'

for (const width of [360, 1280]) {
  test('inspect a join and jump between SQL mismatches at ' + width + 'px', async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.goto((process.env.NEXT_PUBLIC_BASE_PATH || '') + '/sql-check/')
    await expect(page.locator('#status')).toContainText('Fail')
    await expect(page.locator('#summary')).toContainText('+60.00')
    await expect(page.locator('#sql .focus')).toContainText('JOIN items')
    await expect(page.locator('#matrix button')).toHaveCount(24)
    await page.locator('#queries input[value="Q2"]').check()
    await expect(page.locator('#status')).toContainText('Pass')
    await page.getByRole('button', { name: 'Next failing case' }).click()
    await expect(page.locator('#fixture')).toHaveValue('equal')
    await expect(page.locator('#sql .focus')).toContainText('DISTINCT')
    await expect(page.locator('#summary')).toContainText('-50.00')
    await page.getByRole('button', { name: /Two equal installments, Q3,/ }).click()
    await expect(page.locator('#fixture')).toHaveValue('split')
    await expect(page.locator('#sql .focus')).toContainText('EXISTS')
    await expect(page.locator('#status')).toContainText('Pass')
    await expect(page.locator('#mismatch')).toBeDisabled()
    await expect(page.locator('#queries input[value="Q3"]')).toBeChecked()
    await expect(page.locator('#math')).toHaveText('25.00 + 25.00 = 50.00')
    await expect(page.locator('#matrix button[aria-pressed=true]')).toHaveCount(1)
    await page.getByRole('button', { name: /Empty tables, Q1,/ }).click()
    await expect(page.locator('#summary')).toContainText('NULL')
    await expect(page.locator('#summary')).toContainText('N/A')
    await page.locator('#fixture').selectOption('fanout')
    await expect(page.locator('#sources .attention')).toHaveCount(1)
    await page.locator('summary').click()
    await expect(page.locator('#quality dt')).toHaveCount(6)
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBe(true)
  })
}
