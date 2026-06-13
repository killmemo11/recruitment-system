/* Shared notification utility functions */
const NOTIF_FIELDS = {
  name: '[Candidate Name]', position: '[Position]', company: 'Export Credit Guarantee (EGE)',
  company_domain: 'ege.com.eg', phone: '[Phone]', date: '[Date]', time: '[Time]',
  location: '[Location]', interviewer: '[Interviewer]', test_link: '[Test Link]',
  duration: '60 minutes', department: '[Department]', salary: '[Salary]',
  ref_number: '[Ref Number]', stage: '[Stage]'
};

function fillTemplate(tpl, values) {
  let result = tpl;
  Object.entries(values).forEach(([k, v]) => {
    if (v != null) {
      result = result.replace(new RegExp('\\{\\{' + k + '\\}\\}', 'g'), String(v));
    }
  });
  return result;
}

function makeNotifFields(candidate) {
  if (!candidate) return { ...NOTIF_FIELDS };
  const c = candidate;
  return {
    name: c.name, position: c.job_title || '[Position]',
    company: 'Export Credit Guarantee (EGE)', company_domain: 'ege.com.eg',
    phone: c.phone || '[Phone]', date: '[Date]', time: '[Time]',
    location: '[Location]', interviewer: '[Interviewer]', test_link: '[Test Link]',
    duration: '60 minutes', department: c.department || '[Department]',
    salary: '[Salary]', ref_number: '[Ref Number]', stage: c.stage || '[Stage]'
  };
}


