scripts = {'s1_analysis', 's2_pilot_vs_real', 'fig1_struct', 'fig2_flow', ...
    's4_matrix', 'fig3_data', 'fig4_main', 't2_distribution', 't1_timeline', ...
    't9_cube', 't6_events', 'fig5_ablation', 't3_pareto', 't4_sensitivity', ...
    't8_surface', 't5_phase_pred', 's3_design'};
failed = {};
for k = 1:numel(scripts)
    name = scripts{k};
    try
        render_one(name);
        fprintf('OK %s\n', name);
    catch problem
        failed{end+1} = name;
        fprintf(2, 'FAILED %s: %s\n', name, getReport(problem, 'extended'));
        close all force;
    end
end
assert(isempty(failed), 'Failed scripts: %s', strjoin(failed, ', '));

function render_one(name)
    run(name);
end
