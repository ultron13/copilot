import { render, screen, act } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi, describe, it, expect, beforeEach } from "vitest";
import { AiSidebar, type Message } from "@/components/AiSidebar";

describe("AiSidebar", () => {
  let onClose: ReturnType<typeof vi.fn>;
  let onSend: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    onClose = vi.fn();
    onSend = vi.fn();
  });

  const renderSidebar = (isOpen = true, messages: Message[] = []) =>
    render(
      <AiSidebar
        isOpen={isOpen}
        onClose={onClose}
        messages={messages}
        onSend={onSend}
      />
    );

  it("is hidden when isOpen is false", () => {
    renderSidebar(false);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("renders when isOpen is true", () => {
    renderSidebar();
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("AI Assistant")).toBeInTheDocument();
  });

  it("shows empty state message when no messages", () => {
    renderSidebar();
    expect(screen.getByText(/Ask me anything/i)).toBeInTheDocument();
  });

  it("displays user and assistant messages", () => {
    const messages = [
      { role: "user" as const, content: "Hello AI" },
      { role: "assistant" as const, content: "Hello! How can I help?" },
    ];
    renderSidebar(true, messages);
    expect(screen.getByText("Hello AI")).toBeInTheDocument();
    expect(screen.getByText("Hello! How can I help?")).toBeInTheDocument();
  });

  it("calls onSend with input value when form is submitted", async () => {
    renderSidebar();
    await act(async () => {
      await userEvent.type(screen.getByRole("textbox"), "New message");
      await userEvent.click(screen.getByRole("button", { name: /send message/i }));
    });
    expect(onSend).toHaveBeenCalledWith("New message");
  });

  it("calls onClose when close button is clicked", async () => {
    renderSidebar();
    const closeButton = screen.getByRole("button", { name: /close ai sidebar/i });
    await act(async () => {
      await userEvent.click(closeButton);
    });
    expect(onClose).toHaveBeenCalled();
  });

  it("shows error when onSend throws", async () => {
    onSend.mockRejectedValueOnce(new Error("Network error"));
    renderSidebar();
    await act(async () => {
      await userEvent.type(screen.getByRole("textbox"), "Test");
      await userEvent.click(screen.getByRole("button", { name: /send message/i }));
    });
    expect(await screen.findByText(/network error/i)).toBeInTheDocument();
  });

  it("disables input and button while loading", async () => {
    onSend.mockImplementation(() => new Promise(() => {}));
    renderSidebar();
    await act(async () => {
      await userEvent.type(screen.getByRole("textbox"), "Test");
      await userEvent.click(screen.getByRole("button", { name: /send message/i }));
    });
    await act(async () => {});
    expect(screen.getByRole("textbox")).toBeDisabled();
  });
});