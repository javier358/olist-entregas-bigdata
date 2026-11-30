// Consultas para la demostración en clase (se ejecuta con mongosh sobre la base olist_aa4).
// MODO = "estado" (conexión y colecciones) o "consultas" (ejemplos para el negocio).
const modo = (typeof MODO !== "undefined") ? MODO : "estado";

if (modo === "estado") {
  print("Réplica: " + rs.status().set + " | estado: " + rs.status().members[0].stateStr);
  db.getCollectionNames().sort().forEach(c =>
    print(c.padEnd(18) + String(db[c].countDocuments()).padStart(7) + " documentos | " + db[c].getIndexes().length + " índices"));
} else {
  const ultima = db.ejecuciones.find().sort({ fecha: -1 }).limit(1).next();
  print("Última ejecución: " + ultima._id + " | pedidos: " + ultima.pedidos);
  print("\n1) Un pedido completo (documento con artículos y pagos dentro):");
  printjson(db.pedidos.findOne({ semaforo: "rojo", "articulos.1": { $exists: true } },
    { estado_pedido: 1, "cliente.estado": 1, articulos: { $slice: 2 }, pagos: 1, entrega: 1, semaforo: 1, resena: 1 }));
  print("\n2) % a tiempo en los 5 estados con más pedidos (indicadores ya calculados):");
  db.indicadores.find({ ejecucion_id: ultima._id, dimension: "estado" }).sort({ pedidos: -1 }).limit(5)
    .forEach(i => print("   " + i.grupo + ": " + i.porcentaje_a_tiempo + " % a tiempo, " + i.puntaje_promedio + " estrellas"));
  print("\n3) Para Diego: 5 pedidos en camino con más riesgo de atraso:");
  db.alertas_posventa.find({ ejecucion_id: ultima._id, tipo: "riesgo_de_atraso" }).sort({ probabilidad: -1 }).limit(5)
    .forEach(a => print("   " + a.id_pedido.substring(0, 12) + "  " + a.estado_cliente + "  " + Math.round(a.probabilidad * 100) + " %"));
  print("\n4) Agregación: estrellas promedio según días de atraso:");
  db.pedidos.aggregate([
    { $match: { "entrega.a_tiempo": { $ne: null }, "resena.puntaje": { $ne: null } } },
    { $bucket: { groupBy: "$entrega.dias_atraso", boundaries: [0, 1, 4, 8, 10000],
                 output: { pedidos: { $sum: 1 }, estrellas: { $avg: "$resena.puntaje" } } } }
  ]).forEach(b => print("   desde " + b._id + " días: " + b.estrellas.toFixed(2) + " estrellas (" + b.pedidos + " pedidos)"));
}
