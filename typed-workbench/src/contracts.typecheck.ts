import type {Hit} from './app.js';

const valid: Hit = {source:'synthetic.pdf', page:2, start_line:1, end_line:1, quote:'evidence'};
// @ts-expect-error A numeric-looking string is not the actual UI contract's numeric page.
const invalid: Hit = {...valid, page:'2'};
void invalid;
