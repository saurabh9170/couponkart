// CouponKart – main.js

// ── Notification badge ────────────────────────────────────────────────────────
function loadNotifCount() {
  const badge = document.getElementById('notifBadge');
  if (!badge) return;
  fetch('/notifications/count')
    .then(r => r.json())
    .then(data => {
      if (data.count > 0) {
        badge.style.display = 'block';
        badge.textContent = data.count > 9 ? '9+' : data.count;
      } else {
        badge.style.display = 'none';
      }
    })
    .catch(() => {});
}
loadNotifCount();
setInterval(loadNotifCount, 60000);

// ── Copy coupon code ──────────────────────────────────────────────────────────
document.querySelectorAll('.coupon-code-box').forEach(box => {
  box.addEventListener('click', () => {
    const code = box.querySelector('.coupon-code-text')?.textContent?.trim();
    if (!code) return;
    navigator.clipboard.writeText(code).then(() => {
      const hint = box.querySelector('.coupon-code-hint');
      const orig = hint?.textContent;
      if (hint) { hint.textContent = '✓ Copied to clipboard!'; }
      setTimeout(() => { if (hint) hint.textContent = orig; }, 2000);
    });
  });
});

// ── Wishlist AJAX toggle ──────────────────────────────────────────────────────
document.querySelectorAll('.wish-btn').forEach(btn => {
  btn.addEventListener('click', async function(e) {
    e.preventDefault();
    const couponId = this.dataset.couponId;
    try {
      const resp = await fetch(`/wishlist/toggle/${couponId}`, {
        method: 'POST',
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
      });
      const data = await resp.json();
      this.classList.toggle('active', data.status === 'added');
      showToast(data.message, data.status === 'added' ? 'success' : 'info');
    } catch {}
  });
});

// ── Toast helper ─────────────────────────────────────────────────────────────
function showToast(message, type = 'info') {
  const container = document.getElementById('toastContainer') || (() => {
    const c = document.createElement('div');
    c.id = 'toastContainer';
    c.style.cssText = 'position:fixed;top:80px;right:20px;z-index:9999;display:flex;flex-direction:column;gap:8px;';
    document.body.appendChild(c);
    return c;
  })();
  const toast = document.createElement('div');
  const icons = { success: '✓', danger: '✕', info: 'ℹ', warning: '⚠' };
  toast.style.cssText = `
    background:#fff;border-radius:10px;padding:12px 18px;
    box-shadow:0 4px 20px rgba(0,0,0,.15);font-size:.9rem;
    display:flex;align-items:center;gap:10px;min-width:220px;
    border-left:4px solid ${type === 'success' ? '#10B981' : type === 'danger' ? '#EF4444' : '#FF6B35'};
    animation:slideIn .25s ease;
  `;
  toast.innerHTML = `<span>${icons[type]||'ℹ'}</span><span>${message}</span>`;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 3000);
}

// ── Form validation ───────────────────────────────────────────────────────────
document.querySelectorAll('form.needs-validation').forEach(form => {
  form.addEventListener('submit', e => {
    if (!form.checkValidity()) {
      e.preventDefault();
      e.stopPropagation();
    }
    form.classList.add('was-validated');
  });
});

// ── Auto-dismiss alerts ───────────────────────────────────────────────────────
setTimeout(() => {
  document.querySelectorAll('.ck-alert').forEach(a => {
    a.style.transition = 'opacity .5s';
    a.style.opacity = '0';
    setTimeout(() => a.remove(), 500);
  });
}, 4000);

// ── Newsletter Subscribe ──────────────────────────────────────────────────────
document.querySelectorAll('.ck-newsletter-form').forEach(form => {
  form.addEventListener('submit', async function(e) {
    e.preventDefault();
    const email  = this.querySelector('input[name="email"]').value.trim();
    const btn    = this.querySelector('#subBtn');
    const msgBox = this.querySelector('#newsletterMsg');
    if (!email) return;

    btn.disabled    = true;
    btn.textContent = 'Subscribing…';

    try {
      const res  = await fetch('/newsletter/subscribe', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded',
                   'X-Requested-With': 'XMLHttpRequest' },
        body: `email=${encodeURIComponent(email)}`
      });
      const data = await res.json();

      msgBox.style.display = 'block';
      if (data.success) {
        msgBox.style.color   = '#10B981';
        msgBox.textContent   = '✓ ' + data.message;
        btn.textContent      = '✓ Subscribed';
        btn.style.background = '#10B981';
        this.querySelector('input').value = '';
      } else {
        msgBox.style.color = '#FF6B35';
        msgBox.textContent = data.message;
        btn.disabled       = false;
        btn.textContent    = 'Subscribe';
      }
    } catch {
      msgBox.style.display = 'block';
      msgBox.style.color   = '#EF4444';
      msgBox.textContent   = 'Something went wrong. Please try again.';
      btn.disabled         = false;
      btn.textContent      = 'Subscribe';
    }
  });
});

// ── Contact Form AJAX ─────────────────────────────────────────────────────────
const contactForm = document.getElementById('contactForm');
if (contactForm) {
  contactForm.addEventListener('submit', async function(e) {
    e.preventDefault();
    const btn    = document.getElementById('contactBtn');
    const msgBox = document.getElementById('contactMsg');
    const data   = new FormData(this);

    btn.disabled    = true;
    btn.innerHTML   = '<i class="fa fa-spinner fa-spin me-2"></i>Sending…';

    try {
      const res  = await fetch('/contact', {
        method: 'POST',
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
        body: new URLSearchParams(data)
      });
      const json = await res.json();

      msgBox.style.display = 'block';
      if (json.success) {
        msgBox.style.color   = '#10B981';
        msgBox.innerHTML     = '✓ ' + json.message;
        btn.innerHTML        = '✓ Sent!';
        btn.style.background = '#10B981';
        contactForm.reset();
      } else {
        msgBox.style.color = '#EF4444';
        msgBox.textContent = json.message;
        btn.disabled       = false;
        btn.innerHTML      = '<i class="fa fa-paper-plane me-2"></i>Send Message';
      }
    } catch {
      msgBox.style.display = 'block';
      msgBox.style.color   = '#EF4444';
      msgBox.textContent   = 'Something went wrong. Please try again.';
      btn.disabled         = false;
      btn.innerHTML        = '<i class="fa fa-paper-plane me-2"></i>Send Message';
    }
  });
}