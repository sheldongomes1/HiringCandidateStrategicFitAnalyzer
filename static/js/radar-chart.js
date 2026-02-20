/**
 * Radar Chart Implementation for Strategic Fit Canvas
 * Uses Chart.js to create interactive radar charts
 */

function createRadarChart(canvasId, assessmentData) {
    const ctx = document.getElementById(canvasId).getContext('2d');
    
    // Extract dimension names and scores
    const labels = assessmentData.dimensions.map(d => d.name);
    const scores = assessmentData.scores;
    const weights = assessmentData.dimensions.map(d => d.weight);
    
    // Calculate weighted scores for comparison
    const maxPossibleScore = Math.max(...weights) * 10;
    const weightedScores = scores.map((score, index) => {
        return (score * weights[index]) / weights[index] * 10; // Normalize to 10
    });
    
    const chart = new Chart(ctx, {
        type: 'radar',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Candidate Score',
                    data: scores,
                    borderColor: 'rgba(13, 110, 253, 1)',
                    backgroundColor: 'rgba(13, 110, 253, 0.2)',
                    borderWidth: 3,
                    pointBackgroundColor: 'rgba(13, 110, 253, 1)',
                    pointBorderColor: '#fff',
                    pointBorderWidth: 2,
                    pointRadius: 6,
                    pointHoverRadius: 8,
                    fill: true
                },
                {
                    label: 'Job Requirements',
                    data: weights,
                    borderColor: 'rgba(108, 117, 125, 1)',
                    backgroundColor: 'rgba(108, 117, 125, 0.1)',
                    borderWidth: 2,
                    borderDash: [5, 5],
                    pointBackgroundColor: 'rgba(108, 117, 125, 1)',
                    pointBorderColor: '#fff',
                    pointBorderWidth: 1,
                    pointRadius: 4,
                    pointHoverRadius: 6,
                    fill: false
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                title: {
                    display: true,
                    text: 'Skills Assessment Radar',
                    font: {
                        size: 16,
                        weight: 'bold'
                    },
                    padding: 20
                },
                legend: {
                    display: true,
                    position: 'bottom',
                    labels: {
                        padding: 20,
                        usePointStyle: true,
                        font: {
                            size: 12
                        }
                    }
                },
                tooltip: {
                    callbacks: {
                        title: function(context) {
                            return context[0].label;
                        },
                        label: function(context) {
                            const datasetLabel = context.dataset.label;
                            const value = context.parsed.r;
                            
                            if (datasetLabel === 'Candidate Score') {
                                return `${datasetLabel}: ${value}/10`;
                            } else {
                                return `${datasetLabel}: ${value}/10 importance`;
                            }
                        },
                        afterLabel: function(context) {
                            if (context.datasetIndex === 0) {
                                const dimensionIndex = context.dataIndex;
                                const weight = weights[dimensionIndex];
                                const score = scores[dimensionIndex];
                                const percentage = Math.round((score / 10) * 100);
                                return [
                                    `Weight: ${weight}/10`,
                                    `Performance: ${percentage}%`
                                ];
                            }
                            return null;
                        }
                    },
                    backgroundColor: 'rgba(0, 0, 0, 0.8)',
                    titleColor: '#fff',
                    bodyColor: '#fff',
                    borderColor: 'rgba(13, 110, 253, 1)',
                    borderWidth: 1
                }
            },
            scales: {
                r: {
                    beginAtZero: true,
                    min: 0,
                    max: 10,
                    ticks: {
                        stepSize: 2,
                        callback: function(value) {
                            return value + '/10';
                        },
                        font: {
                            size: 10
                        }
                    },
                    grid: {
                        color: 'rgba(128, 128, 128, 0.3)'
                    },
                    angleLines: {
                        color: 'rgba(128, 128, 128, 0.3)'
                    },
                    pointLabels: {
                        font: {
                            size: 12,
                            weight: 'bold'
                        },
                        callback: function(label) {
                            // Wrap long labels
                            if (label.length > 12) {
                                const words = label.split(' ');
                                if (words.length > 1) {
                                    const mid = Math.ceil(words.length / 2);
                                    return [
                                        words.slice(0, mid).join(' '),
                                        words.slice(mid).join(' ')
                                    ];
                                }
                            }
                            return label;
                        }
                    }
                }
            },
            interaction: {
                intersect: false,
                mode: 'point'
            },
            animation: {
                duration: 1500,
                easing: 'easeInOutQuart'
            }
        }
    });
    
    // Add click handler for detailed view
    chart.options.onClick = function(evt, activeElements) {
        if (activeElements.length > 0) {
            const element = activeElements[0];
            const dimensionIndex = element.index;
            const dimension = assessmentData.dimensions[dimensionIndex];
            const score = scores[dimensionIndex];
            
            showDimensionDetail(dimension, score);
        }
    };
    
    return chart;
}

function showDimensionDetail(dimension, score) {
    // Create a modal or alert showing detailed information about the dimension
    const percentage = Math.round((score / 10) * 100);
    let performance = '';
    
    if (score >= 8) {
        performance = 'Excellent';
    } else if (score >= 6) {
        performance = 'Good';
    } else if (score >= 4) {
        performance = 'Average';
    } else {
        performance = 'Needs Improvement';
    }
    
    const message = `
        Dimension: ${dimension.name}
        Score: ${score}/10 (${percentage}%)
        Weight: ${dimension.weight}/10
        Performance: ${performance}
    `;
    
    // Show as a toast or modal - for now just alert
    alert(message);
}

// Utility function to calculate overall fit percentage
function calculateOverallFit(dimensions, scores) {
    let totalWeightedScore = 0;
    let totalWeight = 0;
    
    for (let i = 0; i < dimensions.length; i++) {
        totalWeightedScore += scores[i] * dimensions[i].weight;
        totalWeight += dimensions[i].weight;
    }
    
    return Math.round((totalWeightedScore / (totalWeight * 10)) * 100);
}

// Function to create comparison charts (for future enhancement)
function createComparisonChart(canvasId, candidateData, benchmarkData) {
    const ctx = document.getElementById(canvasId).getContext('2d');
    
    return new Chart(ctx, {
        type: 'radar',
        data: {
            labels: candidateData.dimensions.map(d => d.name),
            datasets: [
                {
                    label: 'Candidate',
                    data: candidateData.scores,
                    borderColor: 'rgba(13, 110, 253, 1)',
                    backgroundColor: 'rgba(13, 110, 253, 0.2)',
                    borderWidth: 2,
                    fill: true
                },
                {
                    label: 'Industry Benchmark',
                    data: benchmarkData.scores,
                    borderColor: 'rgba(25, 135, 84, 1)',
                    backgroundColor: 'rgba(25, 135, 84, 0.2)',
                    borderWidth: 2,
                    fill: true
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                title: {
                    display: true,
                    text: 'Candidate vs Industry Benchmark'
                },
                legend: {
                    display: true,
                    position: 'bottom'
                }
            },
            scales: {
                r: {
                    beginAtZero: true,
                    min: 0,
                    max: 10,
                    ticks: {
                        stepSize: 2
                    }
                }
            }
        }
    });
}

// Export functions for use in other scripts
window.RadarChart = {
    create: createRadarChart,
    createComparison: createComparisonChart,
    calculateOverallFit: calculateOverallFit
};
