import { act, fireEvent, render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import RequestComposer from "../components/request/RequestComposer.jsx";
import ClarifyFlow from "../components/pause/ClarifyFlow.jsx";
import PlanEditor from "../components/pause/PlanEditor.jsx";
import ReportView from "../components/report/ReportView.jsx";
import useDemoRun from "../demo/useDemoRun.js";
import { downloadFile } from "../api.js";

vi.mock("../api.js", () => ({
  downloadFile: vi.fn(),
}));

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("request and pause flows", () => {
  it("submits normalized request details and selected refinements", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<RequestComposer onSubmit={onSubmit} busy={false} />);

    await user.type(screen.getByLabelText("Job title"), "  Data   Analyst ");
    await user.type(screen.getByLabelText("City, region or country"), " Bangalore ");
    await user.click(screen.getByRole("button", { name: "Refine (optional)" }));
    await user.click(screen.getByRole("button", { name: "Senior" }));
    await user.selectOptions(screen.getByRole("combobox", { name: /Currency preference/ }), "USD");
    await user.click(screen.getByRole("switch"));
    await user.click(screen.getByRole("button", { name: /Create market brief/ }));

    expect(onSubmit).toHaveBeenCalledWith({
      role: "Data Analyst",
      location: "Bangalore",
      seniority: "Senior",
      work_mode: null,
      currency: "USD",
      require_plan_approval: true,
    });
  });

  it("trims clarification answers and keeps unanswered questions empty", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(
      <ClarifyFlow
        questions={["What kind of engineer?", "Which Texas location?"]}
        request={{ role: "Engineer", location: "Texas" }}
        onSubmit={onSubmit}
        busy={false}
      />,
    );

    await user.type(screen.getByRole("textbox", { name: /Your answer/ }), "  Software  ");
    await user.click(screen.getByRole("button", { name: "Next question" }));
    await user.click(await screen.findByRole("button", { name: "Review answers" }));
    await user.click(await screen.findByRole("button", { name: "Resume the search" }));

    expect(onSubmit).toHaveBeenCalledWith(["Software", ""]);
  });

  it("sends only edited plan fields when a plan is changed", async () => {
    const user = userEvent.setup();
    const onEdit = vi.fn();
    const plan = {
      title_variants: ["Data Analyst"],
      location: "Bangalore",
      country: "in",
      max_days_old: 30,
      target_postings: 100,
    };
    render(<PlanEditor plan={plan} onApprove={vi.fn()} onEdit={onEdit} busy={false} />);

    await user.clear(screen.getByRole("textbox", { name: /Location/ }));
    await user.type(screen.getByRole("textbox", { name: /Location/ }), "Pune");
    fireEvent.change(screen.getByRole("slider", { name: /Posted within/ }), {
      target: { value: "60" },
    });
    await user.click(screen.getByRole("button", { name: /Save changes and fetch/ }));

    expect(onEdit).toHaveBeenCalledWith({ location: "Pune", max_days_old: 60 });
  });

  it("approves an unchanged plan and enforces the title limit", async () => {
    const user = userEvent.setup();
    const onApprove = vi.fn();
    const plan = {
      title_variants: ["One", "Two", "Three", "Four", "Five"],
      location: "Bangalore",
      country: "in",
      max_days_old: 30,
      target_postings: 100,
    };
    render(<PlanEditor plan={plan} onApprove={onApprove} onEdit={vi.fn()} busy={false} />);

    expect(screen.getByRole("textbox", { name: /Job titles/ }).disabled).toBe(true);
    expect(screen.getByRole("slider", { name: /Posted within/ }).getAttribute("max")).toBe("365");
    expect(screen.getByRole("slider", { name: /Target postings/ }).getAttribute("max")).toBe("300");
    await user.click(screen.getByRole("button", { name: /Approve and fetch jobs/ }));

    expect(onApprove).toHaveBeenCalledOnce();
  });
});

describe("report and demo resilience", () => {
  it("renders a zero-postings report without requiring optional analysis data", () => {
    render(
      <ReportView
        result={{
          brief: {
            role: "Niche Researcher",
            run_notes: { postings_analysed: 0 },
          },
        }}
        events={[]}
        demo
      />,
    );

    expect(screen.getByText("No postings to compare")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Niche Researcher" })).toBeTruthy();
  });

  it("renders partial analysis without evidence or a salary band", () => {
    render(
      <ReportView
        result={{
          brief: {
            role: "Research Analyst",
            summary: "A small set of postings is available.",
            hiring_outlook: { label: "Competitive", reason: "Evidence is limited." },
            insights: [
              {
                text: "One posting mentions research methods.",
                confidence: "Low",
                evidence_count: 1,
              },
            ],
            recommendations: { job_title: "Research Analyst", top_skills: [] },
            run_notes: { postings_analysed: 1, notes: [] },
          },
        }}
        events={[]}
        demo
      />,
    );

    expect(screen.getByText("No posting disclosed pay")).toBeTruthy();
    expect(screen.getByText("No individual posting links were supplied for this finding.")).toBeTruthy();
  });

  it("runs a sample scenario without network calls and hides unavailable CSV data", async () => {
    vi.useFakeTimers();
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);
    const { result } = renderHook(() => useDemoRun("clear"));

    await act(async () => {
      const task = result.current.start({ role: "Data Analyst", location: "Bangalore" });
      await vi.runAllTimersAsync();
      await task;
    });

    expect(result.current.run.status).toBe("done");
    expect(fetchSpy).not.toHaveBeenCalled();

    render(
      <ReportView
        result={result.current.run.result}
        events={result.current.events}
        demo
      />,
    );
    const createObjectURL = vi.fn(() => "blob:demo-brief");
    const revokeObjectURL = vi.fn();
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      value: createObjectURL,
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      value: revokeObjectURL,
    });
    const anchorClick = vi
      .spyOn(HTMLAnchorElement.prototype, "click")
      .mockImplementation(() => {});

    fireEvent.click(document.querySelector(".action-menu summary"));
    expect(screen.queryByRole("button", { name: "Postings CSV" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "JSON" }));
    expect(createObjectURL).toHaveBeenCalledOnce();
    expect(anchorClick).toHaveBeenCalledOnce();
    expect(downloadFile).not.toHaveBeenCalled();
  });
});
