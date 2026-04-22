SELECT 
    t_child.name       AS Batería,
    t_period_0.datetime AS Fecha,
    t_data_0.period_id AS data_period,
    MAX(IIF(t_property.name = 'Charging',      t_data_0.value, NULL)) AS Charging,
    MAX(IIF(t_property.name = 'charge_grid',   t_data_0.value, NULL)) AS charge_grid,
    MAX(IIF(t_property.name = 'charge_gen',    t_data_0.value, NULL)) AS charge_gen
FROM ((((((((t_membership
INNER JOIN t_collection ON t_membership.collection_id = t_collection.collection_id)
INNER JOIN t_object AS t_parent ON t_membership.parent_object_id = t_parent.object_id)
INNER JOIN t_object AS t_child ON t_membership.child_object_id = t_child.object_id)
INNER JOIN t_property ON t_collection.collection_id = t_property.collection_id)
INNER JOIN t_key ON t_membership.membership_id = t_key.membership_id AND t_property.property_id = t_key.property_id)
INNER JOIN t_data_0 ON t_key.key_id = t_data_0.key_id)
INNER JOIN t_phase_4 ON t_data_0.period_id = t_phase_4.period_id)
INNER JOIN t_period_0 ON t_phase_4.interval_id = t_period_0.interval_id)
INNER JOIN t_category ON t_child.category_id = t_category.category_id
WHERE t_collection.collection_id = 80 AND t_property.name IN ('charge_grid', 'charge_gen', 'Charging')
GROUP BY t_child.name, t_period_0.datetime, t_data_0.period_id
ORDER BY t_child.name, t_period_0.datetime;