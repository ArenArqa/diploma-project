import {api, account, on, esc, amd, tab, businessToday, handleError, notify} from './api.js';

const dialog = document.querySelector('#checkout-dialog');
const form = document.querySelector('#checkout-form');
const receiptDialog = document.querySelector('#receipt-dialog');
let order = null, submitting = false, currentReceipt = null;
let orderOffset = 0, ledgerOffset = 0;
const pageSize = 20;
const labels = {paid: 'PAID · DEMO', pending_cash: 'CASH ON PICKUP', refunded: 'REFUNDED · DEMO', cancelled: 'CANCELLED'};

function photo(car) {
  if (!car.image_url) return '<div class="checkout-photo photo-placeholder">Vehicle photo</div>';
  return `<div class="checkout-photo car-photo"><span class="car-image-fallback">Vehicle photo</span><img src="${esc(car.image_url)}" alt="${esc(car.brand.name || car.brand)} ${esc(car.model.name || car.model)}"></div>`;
}
function statusBadge(receipt) {
  return `<span class="payment-status status-${esc(receipt.status)}">${esc(labels[receipt.status])}</span>`;
}
function paymentLabel(receipt) {
  return receipt.payment_method === 'card' ? `${receipt.card_brand} •••• ${receipt.card_last4}` : 'Cash on Pickup';
}
function validateCard() {
  const number = form.elements.card_number, expiry = form.elements.expiry, cvv = form.elements.cvv, holder = form.elements.holder_name;
  const digits = number.value.replace(/ /g, '');
  const checksum = [...digits].reverse().reduce((sum, digit, i) => {
    let value = Number(digit); if (i % 2) { value *= 2; if (value > 9) value -= 9; } return sum + value;
  }, 0);
  const bin = Number(digits.slice(0,4));
  const brand = /^4/.test(digits) && [13,16,19].includes(digits.length) ? 'Visa' :
    digits.length === 16 && ((bin >= 5100 && bin <= 5599) || (bin >= 2221 && bin <= 2720)) ? 'Mastercard' :
    /^9051[0-9]{12}$/.test(digits) ? 'ArCa' : '';
  number.setCustomValidity(/^[0-9]{13,19}$/.test(digits) && checksum % 10 === 0 && brand ? '' : 'Enter a valid Visa, Mastercard, or demo ArCa card number.');
  const today = businessToday(), month = Number(expiry.value.slice(0,2)), year = 2000 + Number(expiry.value.slice(3));
  expiry.setCustomValidity(/^(0[1-9]|1[0-2])\/[0-9]{2}$/.test(expiry.value) && year <= Number(today.slice(0,4)) + 25 && `${year}-${String(month).padStart(2,'0')}` >= today.slice(0,7) ? '' : 'Enter a current or future expiry date as MM/YY.');
  cvv.setCustomValidity(/^[0-9]{3}$/.test(cvv.value) ? '' : 'Enter a three-digit CVV.');
  holder.setCustomValidity(holder.value.trim().length >= 2 ? '' : 'Enter the cardholder name.');
  document.querySelector('#card-validation').textContent = number.value ? (number.validity.valid ? `${brand} · card number valid` : number.validationMessage) : '';
}
function selectMethod() {
  const card = form.elements.payment_method.value === 'card';
  document.querySelector('#checkout-card-fields').hidden = !card;
  document.querySelector('#checkout-card-fields').disabled = !card;
  document.querySelector('#checkout-cash-note').hidden = card;
  for (const name of ['card_number','holder_name','expiry','cvv']) form.elements[name].required = card;
  document.querySelector('#checkout-submit').textContent = card ? 'Complete Payment · Demo' : 'Confirm Order';
  document.querySelectorAll('.payment-option').forEach(label => label.classList.toggle('selected', label.querySelector('input').checked));
}
async function openCheckout({listing, quote = null}) {
  if (!account) { document.querySelector('#auth-dialog').showModal(); return; }
  if (submitting) return;
  const userId = account.id;
  const preview = await api(`/cars/${listing.car.id}/checkout`);
  if (account?.id !== userId || dialog.open) return;
  if ((quote && (quote.listing_id !== preview.listing.id || quote.car_id !== listing.car.id)) || (!quote && preview.listing.listing_type !== 'sale')) throw new Error('The listing changed. Please choose it again.');
  order = {listing: preview.listing, quote, vin: preview.vin, userId: account.id};
  const car = order.listing.car, total = quote ? quote.total_price_amd : order.listing.price_amd;
  form.reset(); selectMethod();
  form.elements.pickup_city.value = order.listing.city;
  document.querySelector('#checkout-summary').innerHTML = `${photo(car)}<div><p class="eyebrow">${quote ? 'RENTAL' : 'PURCHASE'} ORDER</p><h3>${esc(car.brand.name)} ${esc(car.model.name)}</h3><p>${car.year} · VIN <span class="receipt-vin">${esc(preview.vin)}</span></p>${quote ? `<p>${esc(quote.start_date)} → ${esc(quote.end_date)} · ${quote.days} days</p><p class="muted">Quote expires ${new Date(quote.expires_at).toLocaleTimeString()}</p>` : ''}<p class="checkout-total">${amd(total)}</p></div>`;
  document.querySelector('#checkout-error').textContent = '';
  dialog.showModal();
}
document.addEventListener('checkoutrequest', e => openCheckout(e.detail).catch(handleError));
on(form.elements.card_number, 'input', e => { e.target.value = e.target.value.replace(/[^0-9]/g,'').slice(0,19).replace(/(.{4})/g,'$1 ').trim(); validateCard(); });
on(form.elements.expiry, 'input', e => { const value=e.target.value.replace(/[^0-9]/g,'').slice(0,4); e.target.value=value.length > 2 ? `${value.slice(0,2)}/${value.slice(2)}` : value; validateCard(); });
for (const name of ['cvv','holder_name']) on(form.elements[name], 'input', validateCard);
for (const radio of form.querySelectorAll('[name=payment_method]')) on(radio,'change',selectMethod);
dialog.addEventListener('cancel', e => { if (submitting) e.preventDefault(); });
dialog.addEventListener('close', () => { form.reset(); order=null; document.querySelector('#card-validation').textContent=''; });
on(form,'submit',async e => {
  e.preventDefault(); if (!order || submitting) return;
  if (!account || account.id !== order.userId) { dialog.close(); return; }
  if (form.elements.payment_method.value === 'card') validateCard();
  if (!form.reportValidity()) return;
  const customer = order.userId;
  const payload = {payment_method: form.elements.payment_method.value, pickup_city: form.elements.pickup_city.value.trim()};
  if (form.elements.phone.value.trim()) payload.phone = form.elements.phone.value.trim();
  if (payload.payment_method === 'card') payload.card_details = {card_number: form.elements.card_number.value, expiry: form.elements.expiry.value, cvv: form.elements.cvv.value, holder_name: form.elements.holder_name.value.trim()};
  submitting=true; document.querySelector('#checkout-controls').disabled=true; document.querySelector('#checkout-close').disabled=true;
  const submit = document.querySelector('#checkout-submit'); submit.disabled=true; submit.textContent='Confirming your order…';
  document.querySelector('#checkout-error').textContent='';
  try {
    let receipt;
    if (order.quote) {
      const booking=await api('/bookings',{method:'POST',body:{...payload,quote_id:order.quote.id}}); receipt=booking.payment;
    } else {
      receipt=await api(`/cars/${order.listing.car.id}/purchase`,{method:'POST',body:{...payload,expected_listing_id:order.listing.id,expected_amount_amd:order.listing.price_amd}});
    }
    dialog.close();
    if (account?.id !== customer) return;
    showReceipt(receipt);
    document.dispatchEvent(new CustomEvent('checkoutcomplete',{detail:receipt}));
    notify(receipt.payment_method === 'cash' ? 'Order confirmed. Cash is due at handover.' : 'Demo payment completed. Your receipt is ready.');
  } catch(error) {
    if (dialog.open) document.querySelector('#checkout-error').textContent=error.message;
    else handleError(error);
  } finally {
    submitting=false; document.querySelector('#checkout-controls').disabled=false; document.querySelector('#checkout-close').disabled=false;
    submit.disabled=false; selectMethod();
  }
});
function receiptMarkup(receipt, withPhoto = true) {
  return `<p class="eyebrow">AUTOMETRIC · DIPLOMA DEMONSTRATION</p><h2 id="receipt-heading">Order & Payment Receipt</h2><p class="receipt-reference">${esc(receipt.reference_code)}</p>${statusBadge(receipt)}${withPhoto ? photo(receipt.car) : ''}<h3>${esc(receipt.car.brand)} ${esc(receipt.car.model)} · ${receipt.car.year}</h3><dl class="receipt-details"><dt>Order type</dt><dd>${receipt.transaction_type === 'purchase' ? 'Car purchase' : 'Rental reservation'}</dd><dt>VIN</dt><dd class="receipt-vin">${esc(receipt.car.vin)}</dd><dt>Issued</dt><dd>${esc(new Date(receipt.created_at).toLocaleString('en-GB',{timeZone:'Asia/Yerevan'}))} · Yerevan time</dd><dt>Payment method</dt><dd>${esc(paymentLabel(receipt))}</dd><dt>Pickup city</dt><dd>${esc(receipt.pickup_city || 'Arrange with seller')}</dd>${receipt.phone ? `<dt>Contact phone</dt><dd>${esc(receipt.phone)}</dd>` : ''}${receipt.start_date ? `<dt>Rental dates</dt><dd>${esc(receipt.start_date)} → ${esc(receipt.end_date)} · inclusive</dd><dt>Reservation</dt><dd>${esc(receipt.rental_phase || receipt.booking_status)}</dd>` : ''}<dt>Total · AMD</dt><dd class="checkout-total">${amd(receipt.amount_amd)}</dd></dl><p class="receipt-note">${receipt.status === 'pending_cash' ? 'Cash remains due. Arrange pickup with the seller and settle the amount when the keys are handed over.' : receipt.status === 'refunded' ? 'The rental was cancelled and its simulated card payment reversed.' : receipt.status === 'cancelled' ? 'The rental and cash payment obligation were cancelled.' : 'Card payment approved by the local demonstration gateway.'}</p><p class="muted">This is a university demonstration receipt, not a fiscal document. Card payments and refunds are simulated; no money is transferred.</p>`;
}
function showReceipt(receipt) {
  currentReceipt=receipt;
  document.querySelector('#receipt-content').innerHTML=receiptMarkup(receipt);
  if (!receiptDialog.open) receiptDialog.showModal();
}
on('#receipt-print','click',()=>window.print());
on('#receipt-download','click',()=>{
  if (!currentReceipt) return;
  const html=`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(currentReceipt.reference_code)} · AutoMetric receipt</title><style>body{font:16px/1.6 Arial,sans-serif;color:#172d39;max-width:740px;margin:40px auto;padding:24px}h2{font-size:28px}dt{font-weight:bold}dd{margin:0 0 12px}.checkout-total{font-size:24px}.payment-status{display:inline-block;padding:8px;border:1px solid #697b83}.muted,.eyebrow{color:#697b83}.receipt-vin{overflow-wrap:anywhere}</style>${receiptMarkup(currentReceipt,false)}</html>`;
  const url=URL.createObjectURL(new Blob([html],{type:'text/html;charset=utf-8'}));
  const link=document.createElement('a');link.href=url;link.download=`${currentReceipt.reference_code}.html`;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
on('#receipt-orders','click',()=>{receiptDialog.close();tab('orders');loadOrders().catch(handleError);});
function ordersTable(result, received = false) {
  if (!result.items.length) return '<p class="empty">No orders or payments yet.</p>';
  return `<div class="table-wrap"><table><thead><tr><th>Reference / car</th><th>Order</th><th>Payment</th><th>Total</th><th>Status</th><th>Receipt</th></tr></thead><tbody>${result.items.map(r=>`<tr><td><strong>${esc(r.reference_code)}</strong><br>${esc(r.car.brand)} ${esc(r.car.model)} · ${r.car.year}</td><td>${esc(r.transaction_type)}${r.start_date ? `<br>${esc(r.start_date)} → ${esc(r.end_date)}<br>${esc(r.rental_phase)}` : ''}</td><td>${esc(paymentLabel(r))}</td><td>${amd(r.amount_amd)}</td><td>${statusBadge(r)}</td><td><button class="text-button" data-receipt="${r.id}">View receipt ↗</button></td></tr>`).join('')}</tbody></table></div><p class="muted">${result.total} ${received ? 'received orders' : 'orders'} · Cash on pickup is outstanding; card statuses are simulated.</p>`;
}
async function loadOrders() {
  const host=document.querySelector('#orders-list');
  if (!account) { host.innerHTML='<p class="muted">Sign in to see your orders and payments.</p>'; return; }
  const userId=account.id;
  const data=await api(`/payments/my?limit=${pageSize}&offset=${orderOffset}`);
  if(account?.id !== userId)return;
  host.innerHTML=ordersTable(data);
  document.querySelector('#orders-prev').disabled=orderOffset===0;
  document.querySelector('#orders-next').disabled=orderOffset+pageSize>=data.total;
}
async function loadLedger() {
  const host=document.querySelector('#payment-ledger');
  const allowed=account&&['dealer','admin'].includes(account.role);
  document.querySelector('#payment-ledger-panel').hidden=!allowed;
  if(!allowed){host.innerHTML='';return;}
  const userId=account.id;
  const data=await api(`/payments/received?limit=${pageSize}&offset=${ledgerOffset}`);
  if(account?.id !== userId)return;
  host.innerHTML=ordersTable(data,true);
  document.querySelector('#ledger-prev').disabled=ledgerOffset===0;
  document.querySelector('#ledger-next').disabled=ledgerOffset+pageSize>=data.total;
}
for(const host of ['#orders-list','#payment-ledger']) on(host,'click',async e=>{
  const button=e.target.closest('[data-receipt]');if(!button)return;
  const userId=account?.id;
  const receipt=await api(`/payments/${button.dataset.receipt}`);
  if(account?.id === userId && userId)showReceipt(receipt);
});
on('#orders-refresh','click',loadOrders);
on('#orders-prev','click',()=>{orderOffset=Math.max(0,orderOffset-pageSize);return loadOrders();});
on('#orders-next','click',()=>{orderOffset+=pageSize;return loadOrders();});
on('#ledger-refresh','click',loadLedger);
on('#ledger-prev','click',()=>{ledgerOffset=Math.max(0,ledgerOffset-pageSize);return loadLedger();});
on('#ledger-next','click',()=>{ledgerOffset+=pageSize;return loadLedger();});
document.addEventListener('sessionchange',()=>{
  orderOffset=ledgerOffset=0;
  if(!submitting)dialog.close();receiptDialog.close();currentReceipt=null;
  document.querySelector('#receipt-content').innerHTML='';
  loadOrders().catch(handleError);loadLedger().catch(handleError);
});
document.addEventListener('checkoutcomplete',()=>{orderOffset=ledgerOffset=0;loadOrders().catch(handleError);loadLedger().catch(handleError);});
loadOrders().catch(handleError);loadLedger().catch(handleError);
