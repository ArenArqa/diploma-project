import {mountInspection} from './inspection.js';
import {api, account, references, on, esc, businessToday, notify, handleError} from './api.js';
const form = document.querySelector('#publish-form');
let inspection;
function resetInspection(){inspection=mountInspection(document.querySelector('#publish-inspection'),[],{editable:true});}
resetInspection();
const fileInput = document.querySelector('#publish-image');
const preview = document.querySelector('#publish-preview');
let previewUrls = [], carId = null, uploadedFiles = [];
const year = document.querySelector('#publish-year');
year.value = Number(businessToday().slice(0, 4)) - 5;
year.max = Number(businessToday().slice(0, 4)) + 1;
references.then(({models, brands}) => {
  document.querySelector('#publish-model').innerHTML = models.map(m =>
    `<option value="${m.id}">${esc(brands.find(b => b.id === m.brand_id)?.name)} ${esc(m.name)}</option>`).join('');
}).catch(handleError);
function clearPreviews() {
  previewUrls.forEach(url=>URL.revokeObjectURL(url));previewUrls=[];preview.replaceChildren();preview.hidden=true;
}
function selectedFiles() {
  const files=[...fileInput.files];
  if(files.length>12)throw new Error('Choose at most 12 images.');
  for(const file of files)if(!['image/jpeg','image/png','image/webp'].includes(file.type)||!/\.(jpe?g|png|webp)$/i.test(file.name)||file.size>5*1024*1024)throw new Error('Each photograph must be a JPG, PNG, or WebP file of at most 5 MB.');
  return files;
}
on(fileInput,'change',()=>{
  clearPreviews();
  try {
    for(const file of selectedFiles()){
      const img=document.createElement('img');img.alt=file.name;img.src=URL.createObjectURL(file);previewUrls.push(img.src);preview.append(img);preview.hidden=false;
    }
  } catch(error){fileInput.value='';throw error;}
});
on('#publish-open', 'click', () => {
  if (!account) { document.querySelector('#auth-dialog').showModal(); return; }
  document.querySelector('#publish-type option[value=rent]').disabled = account.role === 'user';
  if (account.role === 'user') document.querySelector('#publish-type').value = 'sale';
  document.querySelector('#publish-dialog').showModal();
});
document.addEventListener('sessionchange', () => {
  document.querySelector('#publish-dialog').close();
  form.reset(); resetInspection(); carId = null; uploadedFiles = [];
  document.querySelector('#vehicle-fields').disabled = false;
  document.querySelector('#publish-status').textContent = '';
  clearPreviews();
});
on(form, 'submit', async e => {
  e.preventDefault();
  if (!account) throw new Error('Sign in to publish a listing.');
  const files = selectedFiles();
  const values = Object.fromEntries(new FormData(form));
  const button = form.querySelector('[type=submit]'); button.disabled = true;
  const status = document.querySelector('#publish-status');
  try {
    if (!carId) {
      status.textContent = 'Saving car details…';
      const car = await api('/cars', {method:'POST', body:{
        model_id: values.model_id, vin: values.vin, year: Number(values.year),
        mileage_km: Number(values.mileage_km), fuel_type: values.fuel_type,
        transmission: values.transmission, condition: values.condition,
        damage_reports: inspection.getReports(),
      }});
      carId = car.id;
      document.querySelector('#vehicle-fields').disabled = true;
    }
    if (files.length && (files.length !== uploadedFiles.length || files.some((file,index)=>file!==uploadedFiles[index]))) {
      status.textContent = 'Uploading photographs…';
      const data = new FormData(); files.forEach(file=>data.append('files',file));data.set('replace','true');
      await api(`/cars/${carId}/images`, {method:'POST', body:data});
      uploadedFiles = files;
    }
    await api(`/cars/${carId}`,{method:'PATCH',body:{damage_reports:inspection.getReports()}});
    status.textContent = 'Publishing listing…';
    await api('/listings', {method:'POST', body:{car_id:carId, listing_type:values.listing_type,
      title:values.title, description:values.description, city:values.city, price_amd:values.price_amd}});
    document.querySelector('#publish-dialog').close();
    form.reset(); resetInspection(); carId = null; uploadedFiles = [];
    document.querySelector('#vehicle-fields').disabled = false; status.textContent = '';
    clearPreviews();
    notify('Your listing is published.'); document.dispatchEvent(new Event('listingpublished'));
  } catch (error) {
    status.textContent = carId ? 'Car details saved. Correct the issue and retry to continue with this car.' : '';
    throw error;
  } finally { button.disabled = false; }
});
