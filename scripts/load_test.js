import http from 'k6/http';
import { check } from 'k6';

export const options = {
    summaryTrendStats: [
        'avg', 'min', 'med', 'max', 'p(95)', 'p(99)'
    ],
};

const queries = [
    'Books about space exploration',
    'Stories about friendship and adventure',
    'Detective stories with mysterious murders',
    'Books about artificial intelligence',
    'Romantic stories set in the nineteenth century',
    'Stories about survival on a deserted island',
    'Books about human nature and morality',
    'Science fiction about alien civilizations'
];

export default function () {
    const query = queries[
        (__VU + __ITER) % queries.length
    ];

    const response = http.get(
        `http://localhost:8080/search/semantic?q=${encodeURIComponent(query)}`,
        { timeout: '120s' }
    );

    check(response, {
        'status is 200': (r) => r.status === 200,
    });
}

export function handleSummary(data) {
    return {
        stdout: JSON.stringify(data, null, 2)
    };
}
