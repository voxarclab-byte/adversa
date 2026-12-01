import { render, screen, waitFor } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { App } from "./App";
import { api, Me } from "./api";

const signedIn: Me = {
  id: "user-1",
  email: "operator@demo.adversa.invalid",
  name: "Demo Operator",
  roles: ["owner"],
  workspace: {
    id: "ws-1",
    name: "Adversa Demo",
    synthetic: true,
    residency: "canada",
    retention_days: 90,
    token_budget: 750000,
    quality_mode: "max_quality",
    kill_switch: false,
    organization_name: "Ramprakash Kalyanaraman",
  },
};

test("App renders loading, then signed out, then signed in", async () => {
  const queue: { resolve: (value: Me) => void; reject: (error: Error) => void }[] = [];
  vi.spyOn(api, "me").mockImplementation(
    () => new Promise((resolve, reject) => { queue.push({ resolve, reject }); }),
  );
  vi.spyOn(api, "dashboard").mockResolvedValue({
    judge_label: "Fixture judge",
    workspace_name: "Adversa Demo",
    quality_mode: "max_quality",
    cheap_tier: "off",
    targets: 3,
    pending_reviews: 0,
    open_incidents: 0,
    findings: {},
    campaigns: [],
  });

  render(
    <MemoryRouter initialEntries={["/"]}>
      <App />
    </MemoryRouter>,
  );

  expect(screen.getByText("Loading your session.")).toBeTruthy();
  const beforeSignOut = queue.length;
  queue[0].reject(new Error("no session"));
  expect(await screen.findByText("Not signed in")).toBeTruthy();
  await waitFor(() => expect(queue.length).toBeGreaterThan(beforeSignOut));
  queue[queue.length - 1].resolve(signedIn);
  expect(await screen.findByText(/Signed in as Demo Operator/)).toBeTruthy();
});
