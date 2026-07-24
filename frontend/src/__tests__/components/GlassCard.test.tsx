import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { GlassCard } from "../../components/ui/GlassCard";

describe("GlassCard", () => {
  it("renders its children", () => {
    render(
      <GlassCard>
        <p>Hello from inside the card</p>
      </GlassCard>
    );

    expect(screen.getByText("Hello from inside the card")).toBeInTheDocument();
  });

  it("applies an additional className alongside its defaults", () => {
    render(
      <GlassCard className="custom-class">
        <span>content</span>
      </GlassCard>
    );

    expect(screen.getByText("content").parentElement).toHaveClass("custom-class");
  });
});
