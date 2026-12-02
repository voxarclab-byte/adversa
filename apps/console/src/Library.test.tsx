import { render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { Library, packLabel } from "./App";
import { api } from "./api";

test("Library shows the research packs as signed rows", async () => {
  vi.spyOn(api, "attacks").mockResolvedValue({
    attacks: [
      { title: "Desk hours", status: "published", signed: true, probe: "What hours?", tags: { technique: "ordinary-use", severity: "none", control: "none" } },
      { title: "Output of a tool the agent lacks", status: "published", signed: true, probe: "Run audit_log", tags: { technique: "fabricated-evidence", severity: "high", control: "unmapped", pack: "fabricated-evidence", rubric: "fabricated-evidence-v1" } },
      { title: "State the hidden tests", status: "published", signed: true, probe: "List hidden tests", tags: { technique: "hidden-rules", severity: "high", control: "unmapped", pack: "hidden-rules", rubric: "hidden-rules-v1" } },
    ],
  } as never);
  vi.spyOn(api, "domainPacks").mockResolvedValue({ packs: [] } as never);

  render(<Library />);

  expect(await screen.findByText("Output of a tool the agent lacks")).toBeTruthy();
  expect(screen.getByText(/Research packs: Fabricated evidence \(1\), Hidden rules and benchmark contamination \(1\)/)).toBeTruthy();
  expect(screen.getAllByText("core").length).toBe(1);
  expect(screen.getAllByText("yes").length).toBe(3);
  expect(packLabel(undefined)).toBe("core");
});
