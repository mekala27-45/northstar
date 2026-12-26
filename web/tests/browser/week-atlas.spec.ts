import {test,expect} from "@playwright/test";
test("excluded weeks do not report a percentage change",async({page})=>{
  await page.goto((process.env.NEXT_PUBLIC_BASE_PATH || "")+"/");
  const atlas=page.getByRole("region",{name:"Weekly coverage explorer"});
  await atlas.getByRole("button",{name:"Next excluded week"}).click();
  await expect(atlas.locator("aside strong")).toHaveText("Excluded");
  await expect(atlas.locator("dd").last()).toHaveText("Unavailable");
  await atlas.getByRole("button",{name:"Latest comparable week"}).click();
  await expect(atlas.locator("aside strong")).not.toHaveText("Excluded");
  await page.setViewportSize({width:390,height:844});
  const group=atlas.getByRole("group");
  await group.locator('[aria-pressed=true]').press("Home");
  await expect(group.getByRole("button").first()).toHaveAttribute("aria-pressed","true");
});
