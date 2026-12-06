// Small, dependency-free presentation helpers. Business logic remains in its modules.
const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
let toastTimer, toastExitTimer;
export function showToast(message, error = false) {
  const toast = document.querySelector('#toast');
  clearTimeout(toastTimer); clearTimeout(toastExitTimer);
  toast.textContent = message; toast.classList.toggle('error', error);
  toast.classList.remove('toast-leaving'); toast.hidden = false;
  // A manual popover stays above native modal dialogs without stealing focus.
  if (toast.showPopover && !toast.matches(':popover-open')) toast.showPopover();
  toastTimer = setTimeout(() => {
    toast.classList.add('toast-leaving');
    toastExitTimer = setTimeout(() => {
      if (toast.hidePopover && toast.matches(':popover-open')) toast.hidePopover();
      toast.hidden = true;
    }, reducedMotion() ? 0 : 180);
  }, error ? 8500 : 6500);
}
export function cardSkeletons(count = 9) {
  return Array.from({length: count}, () => `<div class="skeleton-card" aria-hidden="true"><div class="skeleton skeleton-photo"></div><div class="skeleton-body"><div class="skeleton skeleton-line wide"></div><div class="skeleton skeleton-line"></div><div class="skeleton skeleton-line short"></div><div class="skeleton skeleton-price"></div></div></div>`).join('');
}
export function resultSkeleton(label) {
  // Labels are controlled strings, never server or user input.
  return `<div class="result-loading" role="status"><span class="loading-orbit" aria-hidden="true"></span><p>${label}</p><div aria-hidden="true" class="skeleton skeleton-price"></div><div aria-hidden="true" class="skeleton skeleton-line wide"></div><div aria-hidden="true" class="skeleton skeleton-line"></div></div>`;
}
