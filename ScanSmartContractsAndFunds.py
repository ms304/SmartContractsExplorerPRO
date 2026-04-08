# ============================================================
# SCANNER AVEC SURVEILLANCE CONTINUE DES CONTRATS
# ============================================================
!pip install web3 --upgrade

from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware
import time
from datetime import datetime
import json

def scanner_avec_suivi_permanent():
    """
    Scanner qui surveille chaque contrat jusqu'à réception de fonds
    """
    
    print("=" * 70)
    print("🔍 SCANNER BSC - SURVEILLANCE PERMANENTE DES CONTRATS")
    print("=" * 70)
    
    # Connexion
    w3 = Web3(Web3.HTTPProvider('https://bsc-dataseed.binance.org/'))
    w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    
    if not w3.is_connected():
        print("❌ Échec de connexion")
        return
    
    # Dictionnaire pour suivre les contrats : {adresse: {'createur': ..., 'bloc': ..., 'solde_connu': False}}
    contrats_a_surveiller = {}
    contrats_avec_fonds = {}
    total_contrats = 0
    
    print(f"\n🚀 Surveillance active - Ctrl+C pour arrêter\n")
    
    dernier_block = w3.eth.block_number
    
    try:
        while True:
            block_courant = w3.eth.block_number
            
            # PARTIE 1 : Détection des NOUVEAUX contrats
            if block_courant > dernier_block:
                print(f"\n📦 [BLOC {block_courant}] Recherche de nouveaux contrats...")
                
                for block_num in range(dernier_block + 1, block_courant + 1):
                    bloc = w3.eth.get_block(block_num, full_transactions=True)
                    
                    for tx in bloc.transactions:
                        if tx['to'] is None:  # Création de contrat
                            # Calcul adresse contrat
                            from eth_utils import keccak
                            import rlp
                            
                            try:
                                nonce_bytes = tx['nonce'].to_bytes(32, 'big')
                                address_bytes = bytes.fromhex(tx['from'][2:])
                                rlp_encoded = rlp.encode([address_bytes, nonce_bytes])
                                contract_hash = keccak(rlp_encoded)
                                contract_address = Web3.to_checksum_address(contract_hash[-20:].hex())
                                
                                # Vérification initiale
                                balance_wei = w3.eth.get_balance(contract_address)
                                balance_bnb = float(w3.from_wei(balance_wei, 'ether'))
                                
                                # Stocker le contrat pour surveillance future
                                contrats_a_surveiller[contract_address] = {
                                    'createur': tx['from'],
                                    'bloc_creation': block_num,
                                    'hash_tx': tx['hash'].hex(),
                                    'date_decouverte': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                    'solde_connu': balance_bnb > 0
                                }
                                
                                total_contrats += 1
                                
                                if balance_bnb > 0:
                                    contrats_avec_fonds[contract_address] = contrats_a_surveiller[contract_address]
                                    print(f"\n💰 NOUVEAU CONTRAT AVEC FONDS !")
                                    print(f"   📄 Adresse : {contract_address}")
                                    print(f"   💰 Solde initial : {balance_bnb:.6f} BNB")
                                    print(f"   👤 Créateur : {tx['from']}")
                                else:
                                    print(f"\n🆕 Nouveau contrat vide ajouté à la surveillance : {contract_address[:10]}...")
                                    print(f"   👀 Il sera surveillé jusqu'à réception de fonds")
                                    
                            except Exception as e:
                                print(f"⚠️ Erreur lors de l'ajout du contrat : {e}")
                
                dernier_block = block_courant
            
            # PARTIE 2 : RE-VÉRIFICATION des contrats existants (ceux qui sont vides)
            if contrats_a_surveiller:
                contrats_a_retirer = []
                print(f"\n🔍 Re-vérification de {len(contrats_a_surveiller)} contrats...")
                
                for idx, (addr, info) in enumerate(contrats_a_surveiller.items()):
                    # Afficher la progression toutes les 10 vérifications
                    if idx % 10 == 0:
                        print(f"   ↳ Vérification {idx+1}/{len(contrats_a_surveiller)}...")
                    
                    try:
                        # Vérifier le solde actuel
                        balance_wei = w3.eth.get_balance(addr)
                        balance_bnb = float(w3.from_wei(balance_wei, 'ether'))
                        
                        # Si des fonds sont arrivés
                        if balance_bnb > 0 and not info['solde_connu']:
                            print(f"\n" + "=" * 70)
                            print(f"🎉 FONDS DÉTECTÉS SUR CONTRAT PRÉCÉDEMMENT VIDE !")
                            print(f"=" * 70)
                            print(f"📄 Adresse : {addr}")
                            print(f"💰 Nouveau solde : {balance_bnb:.6f} BNB")
                            print(f"👤 Créateur : {info['createur']}")
                            print(f"📅 Créé le : {info['date_decouverte']}")
                            print(f"🔗 Tx création : {info['hash_tx']}")
                            print(f"💡 Le contrat a reçu des fonds après son déploiement !")
                            print(f"=" * 70 + "\n")
                            
                            # Marquer comme ayant des fonds
                            info['solde_connu'] = True
                            info['date_fonds'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            info['solde_final'] = balance_bnb
                            contrats_avec_fonds[addr] = info
                            contrats_a_retirer.append(addr)  # Optionnel : retirer de la surveillance
                            
                        # Si le solde a changé (augmenté) sur un contrat qui avait déjà des fonds
                        elif balance_bnb > 0 and info['solde_connu'] and addr in contrats_avec_fonds:
                            ancien_solde = contrats_avec_fonds[addr].get('solde_final', 0)
                            if balance_bnb != ancien_solde:
                                print(f"\n📈 ÉVOLUTION DES FONDS sur {addr[:10]}...")
                                print(f"   Ancien solde : {ancien_solde:.6f} BNB")
                                print(f"   Nouveau solde : {balance_bnb:.6f} BNB")
                                print(f"   ➕ Augmentation : {balance_bnb - ancien_solde:.6f} BNB")
                                contrats_avec_fonds[addr]['solde_final'] = balance_bnb
                                contrats_avec_fonds[addr]['date_maj'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                                
                    except Exception as e:
                        print(f"⚠️ Erreur vérification {addr[:10]}... : {e}")
                
                # Optionnel : retirer de la surveillance les contrats qui ont reçu des fonds
                for addr in contrats_a_retirer:
                    del contrats_a_surveiller[addr]
            
            # PARTIE 3 : Statistiques
            print(f"\n📊 STATS - {datetime.now().strftime('%H:%M:%S')}")
            print(f"   - Contrats en surveillance : {len(contrats_a_surveiller)}")
            print(f"   - Contrats avec fonds trouvés : {len(contrats_avec_fonds)}")
            print(f"   - Total contrats détectés : {total_contrats}")
            
            # Pause entre les cycles (ajustez selon vos besoins)
            # Attention : plus c'est court, plus vous faites de requêtes API
            time.sleep(30)  # Vérification toutes les 30 secondes
            
    except KeyboardInterrupt:
        print("\n\n" + "=" * 70)
        print("👋 SCANNER ARRÊTÉ")
        print("=" * 70)
        print(f"📊 RAPPORT FINAL :")
        print(f"   - Contrats encore surveillés : {len(contrats_a_surveiller)}")
        print(f"   - Contrats ayant reçu des fonds : {len(contrats_avec_fonds)}")
        
        if contrats_avec_fonds:
            print(f"\n💰 Détail des contrats avec fonds :")
            for addr, info in contrats_avec_fonds.items():
                print(f"   - {addr}")
                print(f"     Créateur : {info['createur']}")
                print(f"     Solde final : {info.get('solde_final', '?')} BNB")
        
        print("=" * 70)

# Lancement
scanner_avec_suivi_permanent()
