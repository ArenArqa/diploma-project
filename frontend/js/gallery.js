import {esc} from './api.js';

export function imageUrls(car) {
  const images = Array.isArray(car.images) && car.images.length ? car.images : [car.image_url].filter(Boolean);
  return [...new Set(images)];
}
export function galleryMarkup(car, fallback) {
  const images=imageUrls(car), title=`${car.brand.name} ${car.model.name}`;
  return `<section class="vehicle-gallery" data-gallery tabindex="0" role="region" aria-label="${esc(title)} photo gallery">
    <div class="gallery-main car-photo detail-photo"><span class="car-image-fallback">${fallback}</span>${images.length?`<img data-gallery-main src="${esc(images[0])}" alt="${esc(title)} · photo 1" decoding="async">`:''}
      <div class="gallery-navigation"><button type="button" class="gallery-arrow" data-gallery-prev aria-label="Previous photo" ${images.length<2?'disabled':''}>←</button><span class="gallery-counter" data-gallery-count aria-live="polite">${images.length?'1':'0'}/${images.length}</span><button type="button" class="gallery-arrow" data-gallery-next aria-label="Next photo" ${images.length<2?'disabled':''}>→</button></div>
    </div>
    <div class="gallery-thumbnails" aria-label="Choose a photo">${images.map((url,index)=>`<button type="button" class="gallery-thumbnail ${index===0?'selected':''}" data-gallery-index="${index}" aria-label="Show photo ${index+1}" aria-pressed="${index===0}"><img src="${esc(url)}" alt="${esc(title)} · thumbnail ${index+1}" loading="lazy"><span>${index+1}</span></button>`).join('')}</div>
    <p class="muted gallery-stock-note">${car.photo_set_id ? `${images.length} verified view${images.length===1?'':'s'} of the same ${esc(car.color?.toLowerCase() || '')} ${esc(car.body_type || 'vehicle')}. ${images.length===1?'Only one verified view is available.':''} Demo stock photos; listing specifications are synthetic.` : 'Seller-provided photographs.'}</p>
  </section>`;
}
export function wireGallery(container, car) {
  const root=container.querySelector('[data-gallery]');
  if(!root)return;
  const images=imageUrls(car);let index=0;
  function show(next) {
    if(!images.length)return;
    index=(next+images.length)%images.length;
    const main=root.querySelector('[data-gallery-main]');
    main.parentElement.classList.remove('has-image');main.hidden=false;main.src=images[index];
    main.alt=`${car.brand.name} ${car.model.name} · photo ${index+1}`;
    root.querySelector('[data-gallery-count]').textContent=`${index+1}/${images.length}`;
    root.querySelectorAll('[data-gallery-index]').forEach((button,i)=>{
      button.classList.toggle('selected',i===index);button.setAttribute('aria-pressed',String(i===index));
    });
  }
  root.addEventListener('click',event=>{
    if(event.target.closest('[data-gallery-prev]'))show(index-1);
    if(event.target.closest('[data-gallery-next]'))show(index+1);
    const thumb=event.target.closest('[data-gallery-index]');if(thumb)show(Number(thumb.dataset.galleryIndex));
  });
  root.addEventListener('keydown',event=>{
    if(event.key==='ArrowLeft'||event.key==='ArrowRight'){event.preventDefault();show(index+(event.key==='ArrowRight'?1:-1));}
  });
  root.querySelectorAll('.gallery-thumbnail img').forEach(img=>img.addEventListener('error',()=>img.hidden=true));
}
