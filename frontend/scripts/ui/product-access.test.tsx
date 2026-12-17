// Products on the Organization page: licence, seats in use, and who may open each product.
import { JSDOM } from "jsdom";
const dom = new JSDOM("<!doctype html><html><head></head><body><div id=root></div></body></html>", { url: "http://localhost/", pretendToBeVisual: true });
for (const k of ["window", "document", "navigator", "localStorage", "HTMLElement", "Node", "KeyboardEvent", "Event", "MouseEvent", "getComputedStyle", "requestAnimationFrame", "cancelAnimationFrame", "File", "FileReader", "Blob"])
  try { Object.defineProperty(globalThis, k, { value: (dom.window as any)[k], configurable: true, writable: true }); } catch { /* read-only */ }
(dom.window as any).matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
const ok = (c: boolean, m: string) => { console.log((c ? "PASS " : "FAIL ") + m); if (!c) process.exitCode = 1; };

(async () => {
  const { render, screen, fireEvent, act, within } = await import("@testing-library/react");
  const { MemoryRouter, Route, Routes } = await import("react-router-dom");
  const { ToastProvider, ConfirmProvider } = await import("../../src/components/ui");
  const { AuthProvider } = await import("../../src/lib/auth");
  const { loadApi } = await import("../../src/lib/api");
  const { default: OrgSettingsPage } = await import("../../src/pages/OrgSettingsPage");
  const api: any = await loadApi();
  const settle = () => act(async () => { await new Promise((r) => setTimeout(r, 400)); });
  const text = () => document.body.textContent ?? "";

  await api.login("demo@geohub.test", "demo");
  const hub = { product: "hub", name: "Geohub", plan: "standard", plan_name: "Organization Standard", licence_kind: "paid", status: "active", status_name: "Active",
    subscription_starts: null, subscription_ends: null, grace_ends: null, limits: {}, features: [], url: null };
  api.orgProducts = async () => [hub, { product: "land", name: "Land Registry", plan: "standard", plan_name: "Land Registry Standard", licence_kind: "paid", status: "active",
    status_name: "Active", subscription_starts: null, subscription_ends: "2027-06-30", grace_ends: null, limits: { seats: 3 }, features: ["parcels"], url: null }];

  render(<MemoryRouter initialEntries={["/settings/organization"]}><AuthProvider><ToastProvider><ConfirmProvider>
    <Routes><Route path="/settings/organization" element={<OrgSettingsPage />} /></Routes>
  </ConfirmProvider></ToastProvider></AuthProvider></MemoryRouter>);
  await screen.findByRole("heading", { name: "Products" }, { timeout: 4000 });
  const card = () => within(screen.getByRole("heading", { name: "Products" }).closest("section") as HTMLElement);
  ok(/Land Registry Standard/.test(text()) && /June/.test(text()) && /2027/.test(text()), "the product's plan and expiry are shown");
  ok(/2 of 3 seats in use/.test(text()), "the owner and the administrator already use two seats");
  const owner = card().getByLabelText("Demo Collector can open Land Registry") as HTMLInputElement;
  ok(owner.disabled && owner.checked, "an owner's access cannot be taken away");

  const musa = card().getByLabelText("Musa Bello can open Land Registry") as HTMLInputElement;
  ok(!musa.checked, "a member has no place until given one");
  fireEvent.click(musa); await settle();
  ok((card().getByLabelText("Musa Bello can open Land Registry") as HTMLInputElement).checked && /3 of 3 seats in use/.test(text()), "giving a place uses a seat");
  fireEvent.click(card().getByLabelText("Tolu Adeyemi can open Land Registry")); await settle();
  ok(/all are in use/.test(text()) && !(card().getByLabelText("Tolu Adeyemi can open Land Registry") as HTMLInputElement).checked, "with every seat used, another place is refused and says why");
  fireEvent.click(card().getByLabelText("Musa Bello can open Land Registry")); await settle();
  ok(/2 of 3 seats in use/.test(text()), "taking a place away frees the seat");
  ok(/Getting started/.test(text()) && /Give people a place in Land Registry/.test(text()), "a new owner sees the first steps, including product access");
  process.exit(process.exitCode ?? 0);
})();
