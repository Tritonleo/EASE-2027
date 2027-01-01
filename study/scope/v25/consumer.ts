import {fetchJSON} from './fetch';
const ctrl = new AbortController();
fetchJSON('data:application/json,{}', {signal: ctrl.signal}); // request
ctrl.abort(); // default
ctrl.abort('navigation'); // string
ctrl.abort({kind: 'navigation'}); // object
ctrl.abort(null); // null
ctrl.abort(false); // false
ctrl.abort(0); // zero
ctrl.abort(''); // empty
ctrl.abort(new Error('sample cancelled')); // error
ctrl.abort(undefined); // undefined
void ctrl.signal.reason; // read_reason
