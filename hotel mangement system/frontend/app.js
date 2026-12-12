const API = "/api";

const state = {
  rooms: [],
  customers: [],
  bookings: [],
  billing: [],
};

// Navigation
const navItems = document.querySelectorAll(".nav-item");
const tabPanels = document.querySelectorAll(".tab-panel");
const pageTitle = document.getElementById("page-title");

function switchTab(tabName) {
  navItems.forEach((btn) => btn.classList.toggle("active", btn.dataset.tab === tabName));
  tabPanels.forEach((panel) => panel.classList.toggle("active", panel.id === `tab-${tabName}`));
  const activeBtn = document.querySelector(`.nav-item[data-tab="${tabName}"]`);
  if (activeBtn) pageTitle.textContent = activeBtn.textContent;
}

navItems.forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

document.getElementById("quick-book-btn").addEventListener("click", () => switchTab("bookings"));

// API Helper
async function apiFetch(path, options = {}) {
  const res = await fetch(`${API}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: "Request failed" }));
    throw new Error(err.error || "Request failed");
  }
  return res.json();
}

function badge(text, type = "info") {
  return `<span class="badge badge-${type}">${text}</span>`;
}

function statusBadge(status) {
  const map = {
    Available: "success",
    Occupied: "warning",
    Maintenance: "danger",
    "Checked-In": "info",
    "Checked-Out": "success",
    Confirmed: "info",
    Paid: "success",
    Pending: "warning",
    Overdue: "danger",
  };
  return badge(status, map[status] || "info");
}

// Load All Data
async function refreshAll() {
  const [dash, rooms, customers, bookings, billing] = await Promise.all([
    apiFetch("/dashboard"),
    apiFetch("/rooms"),
    apiFetch("/customers"),
    apiFetch("/bookings"),
    apiFetch("/billing"),
  ]);

  state.rooms = rooms;
  state.customers = customers;
  state.bookings = bookings;
  state.billing = billing;

  renderDashboard(dash, bookings);
  renderRooms(rooms);
  renderCustomers(customers);
  renderBookings(bookings);
  renderBilling(billing);
  populateBookingSelectors();
}

function renderDashboard(dash, bookings) {
  document.getElementById("dashboard-stats").innerHTML = `
    <div class="stat-card">
      <div class="label">Occupancy Rate</div>
      <div class="value">${dash.occupancy_rate}%</div>
      <div class="sub">${dash.occupied_rooms} / ${dash.total_rooms} rooms occupied</div>
    </div>
    <div class="stat-card">
      <div class="label">Active Bookings</div>
      <div class="value">${dash.active_bookings}</div>
      <div class="sub">${dash.available_rooms} rooms available</div>
    </div>
    <div class="stat-card">
      <div class="label">Paid Revenue</div>
      <div class="value">$${dash.paid_revenue.toFixed(2)}</div>
      <div class="sub">Pending: $${dash.pending_revenue.toFixed(2)}</div>
    </div>
    <div class="stat-card">
      <div class="label">Client Mix</div>
      <div class="value">${dash.total_customers}</div>
      <div class="sub">${dash.individual_customers} Individual &bull; ${dash.corporate_customers} Corporate</div>
    </div>
  `;

  document.getElementById("dashboard-recent-bookings").innerHTML = bookings
    .slice(0, 6)
    .map(
      (b) => `
      <tr>
        <td><strong>${b.invoice_number || "-"}</strong></td>
        <td>${b.customer_name}${b.company_name ? ` <small>(${b.company_name})</small>` : ""}</td>
        <td>${badge(b.client_type, b.client_type === "Corporate" ? "info" : "success")}</td>
        <td>Room ${b.room_number} (${b.room_type})</td>
        <td>${b.check_in} &rarr; ${b.check_out}</td>
        <td><strong>$${Number(b.total_amount || 0).toFixed(2)}</strong></td>
        <td>${statusBadge(b.status)}</td>
      </tr>`
    )
    .join("");
}

function renderRooms(rooms) {
  document.getElementById("rooms-table").innerHTML = rooms
    .map(
      (r) => `
      <tr>
        <td><strong>${r.room_number}</strong></td>
        <td>${r.room_type}</td>
        <td>Floor ${r.floor}</td>
        <td>$${Number(r.base_rate).toFixed(2)}</td>
        <td>${statusBadge(r.status)}</td>
        <td>
          ${
            r.status !== "Occupied"
              ? `<button class="btn btn-sm btn-outline" onclick="toggleRoomMaintenance(${r.id}, '${r.status}')">
                  ${r.status === "Maintenance" ? "Mark Available" : "Maintenance"}
                </button>`
              : "<small>In Use</small>"
          }
        </td>
      </tr>`
    )
    .join("");
}

function renderCustomers(customers) {
  document.getElementById("customers-table").innerHTML = customers
    .map(
      (c) => `
      <tr>
        <td><strong>${c.name}</strong></td>
        <td>${badge(c.client_type, c.client_type === "Corporate" ? "info" : "success")}</td>
        <td>${c.company_name || "-"}</td>
        <td>${c.discount_rate}%</td>
        <td>${c.email}<br><small>${c.phone}</small></td>
      </tr>`
    )
    .join("");
}

function renderBookings(bookings) {
  document.getElementById("bookings-table").innerHTML = bookings
    .map(
      (b) => `
      <tr>
        <td><strong>${b.room_number}</strong></td>
        <td>${b.customer_name}</td>
        <td>${b.nights}</td>
        <td>$${Number(b.total_amount || 0).toFixed(2)}</td>
        <td>${statusBadge(b.status)}</td>
        <td>
          ${
            b.status === "Checked-In"
              ? `<button class="btn btn-sm btn-success" onclick="checkoutBooking(${b.id})">Check Out</button>`
              : "-"
          }
        </td>
      </tr>`
    )
    .join("");
}

function renderBilling(invoices) {
  document.getElementById("billing-table").innerHTML = invoices
    .map(
      (i) => `
      <tr>
        <td><strong>${i.invoice_number}</strong></td>
        <td>${i.customer_name}${i.company_name ? `<br><small>${i.company_name}</small>` : ""}</td>
        <td>${badge(i.billing_cycle, i.billing_cycle === "Monthly-Corporate" ? "info" : "success")}</td>
        <td>Room ${i.room_number} (${i.nights}n)</td>
        <td>$${Number(i.base_rent).toFixed(2)}</td>
        <td>-$${Number(i.discount_amount).toFixed(2)}</td>
        <td>$${Number(i.tax_amount).toFixed(2)}</td>
        <td>$${Number(i.extra_charges).toFixed(2)}</td>
        <td><strong>$${Number(i.total_amount).toFixed(2)}</strong></td>
        <td>${statusBadge(i.payment_status)}</td>
        <td>
          ${
            i.payment_status !== "Paid"
              ? `<button class="btn btn-sm btn-primary" onclick="markInvoicePaid(${i.id})">Mark Paid</button>`
              : "<small>Settled</small>"
          }
        </td>
      </tr>`
    )
    .join("");
}

function populateBookingSelectors() {
  const custSelect = document.getElementById("book-customer");
  custSelect.innerHTML = state.customers
    .map(
      (c) =>
        `<option value="${c.id}">${c.name} (${c.client_type}${
          c.client_type === "Corporate" ? ` - ${c.discount_rate}% off` : ""
        })</option>`
    )
    .join("");

  const roomSelect = document.getElementById("book-room");
  const available = state.rooms.filter((r) => r.status === "Available");
  roomSelect.innerHTML = available.length
    ? available
        .map((r) => `<option value="${r.id}">Room ${r.room_number} — ${r.room_type} ($${r.base_rate}/night)</option>`)
        .join("")
    : `<option value="">No rooms available</option>`;

  updateRentPreview();
}

// Automated Rent Preview
async function updateRentPreview() {
  const roomId = document.getElementById("book-room").value;
  const customerId = document.getElementById("book-customer").value;
  const checkIn = document.getElementById("book-checkin").value;
  const checkOut = document.getElementById("book-checkout").value;
  const extra = document.getElementById("book-extra").value || 0;
  const preview = document.getElementById("rent-preview");

  if (!roomId || !customerId || !checkIn || !checkOut) {
    preview.textContent = "Select a room, client, and dates to preview automated rent.";
    return;
  }

  const nights = Math.max(1, Math.round((new Date(checkOut) - new Date(checkIn)) / 86400000));
  const calc = await apiFetch(
    `/rent-preview?room_id=${roomId}&customer_id=${customerId}&nights=${nights}&extra_charges=${extra}`
  );

  preview.innerHTML = `
    <div><strong>Automated Rent Breakdown (${calc.billing_cycle})</strong></div>
    <div>Base Rent (${calc.nights} nights): <strong>$${calc.base_rent.toFixed(2)}</strong></div>
    <div>Corporate Discount (${calc.discount_rate}%): <strong>-$${calc.discount_amount.toFixed(2)}</strong></div>
    <div>Tax (12% GST): <strong>$${calc.tax_amount.toFixed(2)}</strong> &bull; Extras: <strong>$${calc.extra_charges.toFixed(2)}</strong></div>
    <div style="margin-top:4px;font-size:15px;">Total Payable: <strong>$${calc.total_amount.toFixed(2)}</strong></div>
  `;
}

["book-room", "book-customer", "book-checkin", "book-checkout", "book-extra"].forEach((id) => {
  document.getElementById(id).addEventListener("change", updateRentPreview);
});

// Forms
document.getElementById("cust-type").addEventListener("change", (e) => {
  document.getElementById("corporate-fields").classList.toggle("hidden", e.target.value !== "Corporate");
});

document.getElementById("booking-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  await apiFetch("/bookings", {
    method: "POST",
    body: JSON.stringify({
      customer_id: document.getElementById("book-customer").value,
      room_id: document.getElementById("book-room").value,
      check_in: document.getElementById("book-checkin").value,
      check_out: document.getElementById("book-checkout").value,
      extra_charges: document.getElementById("book-extra").value || 0,
      notes: document.getElementById("book-notes").value,
    }),
  });
  e.target.reset();
  setDefaultDates();
  await refreshAll();
});

document.getElementById("room-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  await apiFetch("/rooms", {
    method: "POST",
    body: JSON.stringify({
      room_number: document.getElementById("room-number").value,
      floor: document.getElementById("room-floor").value,
      room_type: document.getElementById("room-type").value,
      base_rate: document.getElementById("room-rate").value,
      amenities: document.getElementById("room-amenities").value,
    }),
  });
  e.target.reset();
  await refreshAll();
});

document.getElementById("customer-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const clientType = document.getElementById("cust-type").value;
  await apiFetch("/customers", {
    method: "POST",
    body: JSON.stringify({
      client_type: clientType,
      name: document.getElementById("cust-name").value,
      email: document.getElementById("cust-email").value,
      phone: document.getElementById("cust-phone").value,
      company_name: clientType === "Corporate" ? document.getElementById("cust-company").value : "",
      tax_id: clientType === "Corporate" ? document.getElementById("cust-taxid").value : "",
      discount_rate: clientType === "Corporate" ? document.getElementById("cust-discount").value : 0,
    }),
  });
  e.target.reset();
  document.getElementById("corporate-fields").classList.add("hidden");
  await refreshAll();
});

// Actions
window.toggleRoomMaintenance = async (id, currentStatus) => {
  const next = currentStatus === "Maintenance" ? "Available" : "Maintenance";
  await apiFetch(`/rooms/${id}`, { method: "PATCH", body: JSON.stringify({ status: next }) });
  await refreshAll();
};

window.checkoutBooking = async (id) => {
  await apiFetch(`/bookings/${id}/checkout`, { method: "PATCH", body: JSON.stringify({}) });
  await refreshAll();
};

window.markInvoicePaid = async (id) => {
  await apiFetch(`/billing/${id}/pay`, { method: "PATCH", body: JSON.stringify({}) });
  await refreshAll();
};

function setDefaultDates() {
  const today = new Date();
  const tomorrow = new Date(today);
  tomorrow.setDate(today.getDate() + 2);
  document.getElementById("book-checkin").value = today.toISOString().split("T")[0];
  document.getElementById("book-checkout").value = tomorrow.toISOString().split("T")[0];
}

setDefaultDates();
refreshAll();
