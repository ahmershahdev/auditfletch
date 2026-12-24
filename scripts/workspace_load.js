import http from 'k6/http';
import { Counter } from 'k6/metrics';
import { check, sleep } from 'k6';

const base = __ENV.SERVICE === 'candidate' ? 'http://local-workspace-qa:8000' : 'http://app:8000';
const headers = {Host: '127.0.0.1:8000'};
const users = JSON.parse(open('/qa/accounts.json'));
const plans = {
  smoke: [{duration:'10s',target:1}],
  baseline: [{duration:'20s',target:5},{duration:'20s',target:10}],
  stress: [{duration:'30s',target:15},{duration:'30s',target:22},{duration:'20s',target:3}],
  spike: [{duration:'5s',target:2},{duration:'2s',target:25},{duration:'10s',target:25},{duration:'10s',target:2}],
  soak: [{duration:'5m',target:5}],
};
const profile = __ENV.PROFILE || 'smoke';
const sharedLogin = profile === "sharedLogin";
const activeSession = ['sessionStress', 'sessionSpike', 'sessionSoak'].includes(profile);
const authenticated = new Counter('authenticated_sessions');
const deferred = new Counter('deferred_sign_ins');
if (activeSession) {
  // Loopback QA shares one source IP. Stage real logins before measuring traffic from active sessions.
  const workload = {
    sessionStress: [{duration: '90s', target: 25}, {duration: '30s', target: 2}],
    sessionSpike: [{duration: '5s', target: 25}, {duration: '10s', target: 25}, {duration: '10s', target: 2}],
    sessionSoak: [{duration: '10m', target: 25}, {duration: '20s', target: 0}],
  };
  plans[profile] = [
    {duration: '200s', target: 25},
    {duration: '20s', target: 25},
    ...workload[profile],  ];
}
export const options = {
  ...(sharedLogin ? {scenarios: {admission: {executor: 'per-vu-iterations', vus: 25, iterations: 1}}}
                   : {stages: plans[profile]}),
  noCookiesReset: true,
  thresholds: {
    ...(activeSession ? {authenticated_sessions: ['count==25']} : {}),
    ...(sharedLogin ? {authenticated_sessions: ['count==10'], deferred_sign_ins: ['count==15']} : {}),
    http_req_failed:['rate==0'], checks:['rate==1'], http_req_duration:['p(95)<4000']},
  summaryTrendStats: ['med','p(95)','p(99)','max'],
};

export default function () {
  const user = users[__VU-1];
  if (__ITER === 0) {
    const form = http.get(base + '/account/login/', {headers});
    const csrf = form.html().find('input[name=csrfmiddlewaretoken]').first().attr('value');
    const response = http.post(base + '/account/login/', {
      username: user.email, password: user.password, csrfmiddlewaretoken: csrf,
    }, {
      headers, redirects: 0,
      responseCallback: sharedLogin ? http.expectedStatuses(302, 429) : http.expectedStatuses(302),
    });
    if (sharedLogin && response.status === 429) {
      deferred.add(1);
      check(response, {'retry guidance': r => r.headers['Retry-After'] === '60' && r.body.includes('1 minute')});
      return;
    }
    if (check(response, {'signed in': r => r.status === 302})) {
      authenticated.add(1);
      if (sharedLogin) {
        const dashboard = http.get(base + '/workspace/', {headers, redirects: 0});
        check(dashboard, {'admitted session works': r => r.status === 200});
        return;
      }
    }
  }
  if (!http.cookieJar().cookiesForURL(base + '/workspace/').sessionid) {
    sleep(5);
    return;
  }
  if (profile === 'sessionSpike' && __ITER === 0) {
    const start = Number(__ENV.BURST_AT);
    sleep(Math.max(0, start - Date.now()/1000));
  }
  for (const route of ['','reports/','api/v1/records/','controls/']) {
    const response = http.get(base + '/workspace/' + route, {headers, redirects:0});
    check(response, {'workspace available': r => r.status === 200});
    sleep(activeSession ? 6 : 3);
  }
}
